"""Connector configuration management and base interface (git-ignored secrets)."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


SECRET_KEYS = {"password", "api_key", "token", "secret"}


@dataclass
class ConnectorProfile:
    id: str
    kind: str  # postgres | neo4j | qdrant
    name: str
    config: dict[str, Any] = field(default_factory=dict)
    is_managed_local: bool = False

    def safe_dict(self) -> dict[str, Any]:
        masked_cfg = {}
        for k, v in self.config.items():
            if k.lower() in SECRET_KEYS and v:
                masked_cfg[k] = "********"
            else:
                masked_cfg[k] = v
        return {
            "id": self.id,
            "kind": self.kind,
            "name": self.name,
            "config": masked_cfg,
            "has_secret": any(bool(self.config.get(k)) for k in SECRET_KEYS),
            "is_managed_local": self.is_managed_local,
        }


def default_local_profiles() -> list[ConnectorProfile]:
    return [
        ConnectorProfile(
            id="local-postgres",
            kind="postgres",
            name="Local PostgreSQL 17.4 (Managed Stack)",
            config={"host": "127.0.0.1", "port": 15432, "dbname": "akasic_demo", "user": "postgres", "password": ""},
            is_managed_local=True,
        ),
        ConnectorProfile(
            id="local-neo4j",
            kind="neo4j",
            name="Local Neo4j 5.26 (Managed Stack)",
            config={"uri": "bolt://127.0.0.1:17687", "user": "", "password": ""},
            is_managed_local=True,
        ),
        ConnectorProfile(
            id="local-qdrant",
            kind="qdrant",
            name="Local Qdrant Vector DB (Managed Stack)",
            config={"host": "127.0.0.1", "port": 16333, "api_key": ""},
            is_managed_local=True,
        ),
    ]


class ConnectorManager:
    def __init__(self, config_path: str | Path):
        self.config_path = Path(config_path)
        self.profiles: dict[str, ConnectorProfile] = {}
        self.load()

    def load(self):
        self.profiles = {p.id: p for p in default_local_profiles()}
        if self.config_path.exists():
            try:
                raw = json.loads(self.config_path.read_text(encoding="utf-8"))
                for item in raw.get("profiles", []):
                    p = ConnectorProfile(**item)
                    self.profiles[p.id] = p
            except Exception:
                pass

    def save(self):
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        # Do not write default built-in local presets unless user added/modified custom entries
        data = {"profiles": [asdict(p) for p in self.profiles.values()]}
        self.config_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def list_safe(self) -> list[dict[str, Any]]:
        return [p.safe_dict() for p in self.profiles.values()]

    def upsert(self, kind: str, name: str, config: dict[str, Any], conn_id: str | None = None) -> ConnectorProfile:
        cid = conn_id or f"{kind}-{uuid.uuid4().hex[:8]}"
        existing = self.profiles.get(cid)
        merged_cfg = dict(existing.config) if existing else {}
        for k, v in config.items():
            # Keep existing secret if masked sentinel passed from UI
            if k.lower() in SECRET_KEYS and v == "********":
                continue
            merged_cfg[k] = v
        prof = ConnectorProfile(
            id=cid,
            kind=kind.lower(),
            name=name,
            config=merged_cfg,
            is_managed_local=existing.is_managed_local if existing else False,
        )
        self.profiles[cid] = prof
        self.save()
        return prof

    def delete(self, conn_id: str) -> bool:
        if conn_id in self.profiles:
            del self.profiles[conn_id]
            self.save()
            return True
        return False

    def get(self, conn_id: str) -> ConnectorProfile | None:
        return self.profiles.get(conn_id)


def instantiate_connector(profile: ConnectorProfile):
    from akasic.connectors.postgres_conn import PostgresConnector
    from akasic.connectors.neo4j_conn import Neo4jConnector
    from akasic.connectors.qdrant_conn import QdrantConnector

    k = profile.kind.lower()
    if k in ("postgres", "postgresql"):
        return PostgresConnector(profile.config)
    if k == "neo4j":
        return Neo4jConnector(profile.config)
    if k == "qdrant":
        return QdrantConnector(profile.config)
    raise ValueError(f"Unsupported connector kind: {profile.kind}")
