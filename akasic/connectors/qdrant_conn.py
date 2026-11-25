"""Real Qdrant Vector DB connector (official qdrant-client)."""

from __future__ import annotations

import time
from typing import Any, Iterator


class QdrantConnector:
    def __init__(self, config: dict[str, Any]):
        self.host = config.get("host", "127.0.0.1")
        self.port = int(config.get("port", 16333))
        self.url = config.get("url", "")
        self.api_key = config.get("api_key", "") or None

    def _client(self):
        from qdrant_client import QdrantClient
        if self.url:
            return QdrantClient(url=self.url, api_key=self.api_key, timeout=4.0)
        return QdrantClient(host=self.host, port=self.port, api_key=self.api_key, timeout=4.0)

    def test_connection(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        try:
            qc = self._client()
            cols = [c.name for c in qc.get_collections().collections]
            return {
                "connected": True,
                "kind": "qdrant",
                "collections": cols,
                "collection_count": len(cols),
                "ping_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "provenance": "LIVE",
            }
        except Exception as e:
            return {
                "connected": False,
                "kind": "qdrant",
                "error": str(e),
                "ping_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }

    def introspect(self) -> dict[str, Any]:
        qc = self._client()
        out = []
        for col in qc.get_collections().collections:
            info = qc.get_collection(col.name)
            vec_cfg = info.config.params.vectors
            dim = getattr(vec_cfg, "size", 64)
            dist = str(getattr(vec_cfg, "distance", "Cosine")).lower()
            if "cos" in dist:
                metric = "cosine"
            elif "dot" in dist:
                metric = "dot"
            else:
                metric = "l2"
            pts, _ = qc.scroll(collection_name=col.name, limit=1, with_payload=True, with_vectors=False)
            payload_keys = sorted(pts[0].payload.keys()) if pts and pts[0].payload else []
            out.append({
                "name": col.name,
                "points_count": int(info.points_count or 0),
                "dim": int(dim),
                "metric": metric,
                "payload_keys": payload_keys,
            })
        return {"kind": "qdrant", "collections": out, "provenance": "LIVE"}

    def stream_vectors(self, collection_name: str, batch_size: int = 500) -> Iterator[list[dict[str, Any]]]:
        qc = self._client()
        offset = None
        while True:
            pts, next_offset = qc.scroll(
                collection_name=collection_name,
                limit=batch_size,
                offset=offset,
                with_payload=True,
                with_vectors=True,
            )
            if not pts:
                break
            yield [
                {
                    "id": p.id,
                    "vector": p.vector,
                    "payload": dict(p.payload or {}),
                }
                for p in pts
            ]
            if next_offset is None:
                break
            offset = next_offset
