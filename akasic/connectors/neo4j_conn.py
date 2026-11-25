"""Real Neo4j Bolt connector (official neo4j Python driver)."""

from __future__ import annotations

import time
from typing import Any, Iterator


class Neo4jConnector:
    def __init__(self, config: dict[str, Any]):
        self.uri = config.get("uri", "bolt://127.0.0.1:17687")
        self.user = config.get("user", "")
        self.password = config.get("password", "")
        self.database = config.get("database", "neo4j")

    def _driver(self):
        from neo4j import GraphDatabase
        auth = (self.user, self.password) if self.user else None
        return GraphDatabase.driver(self.uri, auth=auth, connection_timeout=4.0)

    def test_connection(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        driver = None
        try:
            driver = self._driver()
            driver.verify_connectivity()
            with driver.session(database=self.database) as sess:
                comp = sess.run("CALL dbms.components() YIELD name, versions RETURN name, versions LIMIT 1").single()
                nodes = sess.run("MATCH (n) RETURN count(n) AS c").single()["c"]
                rels = sess.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
            return {
                "connected": True,
                "kind": "neo4j",
                "version": str(comp["versions"][0]) if comp else "5.x",
                "nodes": int(nodes),
                "relationships": int(rels),
                "ping_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "provenance": "LIVE",
            }
        except Exception as e:
            return {
                "connected": False,
                "kind": "neo4j",
                "error": str(e),
                "ping_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        finally:
            if driver:
                driver.close()

    def introspect(self) -> dict[str, Any]:
        driver = self._driver()
        try:
            labels_out: list[dict[str, Any]] = []
            rels_out: list[dict[str, Any]] = []
            with driver.session(database=self.database) as sess:
                lbls = [r[0] for r in sess.run("CALL db.labels() YIELD label RETURN label ORDER BY label")]
                for lbl in lbls:
                    cnt = sess.run(f"MATCH (n:`{lbl}`) RETURN count(n) AS c").single()["c"]
                    sample = sess.run(f"MATCH (n:`{lbl}`) RETURN keys(n) AS ks LIMIT 1").single()
                    labels_out.append({
                        "name": lbl,
                        "count": int(cnt),
                        "properties": list(sample["ks"]) if sample else [],
                    })
                rtypes = [r[0] for r in sess.run("CALL db.relationshipTypes() YIELD relationshipType RETURN relationshipType ORDER BY relationshipType")]
                for rt in rtypes:
                    cnt = sess.run(f"MATCH ()-[r:`{rt}`]->() RETURN count(r) AS c").single()["c"]
                    sample = sess.run(f"MATCH (a)-[r:`{rt}`]->(b) RETURN labels(a) AS sl, keys(r) AS ks, labels(b) AS dl LIMIT 1").single()
                    rels_out.append({
                        "name": rt,
                        "count": int(cnt),
                        "src_labels": list(sample["sl"]) if sample else [],
                        "dst_labels": list(sample["dl"]) if sample else [],
                        "properties": list(sample["ks"]) if sample else [],
                    })
            return {"kind": "neo4j", "labels": labels_out, "relationship_types": rels_out, "provenance": "LIVE"}
        finally:
            driver.close()

    def stream_nodes(self, label: str, batch_size: int = 500) -> Iterator[list[dict[str, Any]]]:
        driver = self._driver()
        try:
            skip = 0
            with driver.session(database=self.database) as sess:
                while True:
                    recs = list(sess.run(
                        f"MATCH (n:`{label}`) RETURN properties(n) AS props, elementId(n) AS eid SKIP $skip LIMIT $lim",
                        skip=skip,
                        lim=batch_size,
                    ))
                    if not recs:
                        break
                    batch = []
                    for r in recs:
                        p = dict(r["props"])
                        if "id" not in p:
                            p["id"] = str(r["eid"])
                        batch.append(p)
                    yield batch
                    skip += len(recs)
        finally:
            driver.close()

    def stream_relationships(self, rel_type: str, batch_size: int = 500) -> Iterator[list[dict[str, Any]]]:
        driver = self._driver()
        try:
            skip = 0
            with driver.session(database=self.database) as sess:
                while True:
                    recs = list(sess.run(
                        f"MATCH (a)-[r:`{rel_type}`]->(b) "
                        "RETURN coalesce(a.id, elementId(a)) AS src, coalesce(b.id, elementId(b)) AS dst, properties(r) AS props "
                        "SKIP $skip LIMIT $lim",
                        skip=skip,
                        lim=batch_size,
                    ))
                    if not recs:
                        break
                    yield [{"src": r["src"], "dst": r["dst"], "props": dict(r["props"])} for r in recs]
                    skip += len(recs)
        finally:
            driver.close()
