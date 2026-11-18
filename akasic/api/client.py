"""
Python DBAPI Connection Client for Akasic-Hybrid.

Usage:
    import akasic
    conn = akasic.connect("./data/demo_db")
    res = conn.execute(
        '''
        SELECT v.id, v.model, v.battery_health_pct
        FROM vehicles v
        WHERE v.status = 'available' AND v.battery_health_pct > 80
        ORDER BY distance(v.embedding, $q)
        LIMIT 10
        WITH RECALL 0.95;
        ''',
        params={"q": [0.1, 0.2, ...]}
    )
    for row in res.rows:
        print(row)
"""

from __future__ import annotations
from pathlib import Path
from typing import Any, Dict, List, Optional

from akasic.api.parser.grammar import HybridParser
from akasic.api.planner_bridge.bridge import EngineCoordinator, QueryResult
from akasic.catalog.schema import Catalog


class Connection:
    def __init__(self, db_path: str | Path = "./data/default_db"):
        self.db_path = Path(db_path)
        self.catalog_path = self.db_path / "catalog.json"

        if self.catalog_path.exists():
            catalog = Catalog.load(self.catalog_path)
        else:
            catalog = Catalog()

        self.coordinator = EngineCoordinator(data_dir=self.db_path, catalog=catalog)
        self.parser = HybridParser()

    def execute(self, sql: str, params: Optional[Dict[str, Any]] = None) -> QueryResult:
        """Parse and execute hybrid SQL/Cypher statement."""
        ast = self.parser.parse(sql)
        res = self.coordinator.execute_ast(ast, params=params)
        # Save updated catalog if DDL modified it
        if ast.query_type in ("CREATE_TABLE", "CREATE_REL_TABLE", "CREATE_INDEX"):
            self.coordinator.catalog.save(self.catalog_path)
        return res

    def close(self):
        self.coordinator.save_state()
        self.coordinator.wal_manager.close()
        self.coordinator.buffer_manager.flush_all()
        self.coordinator.catalog.save(self.catalog_path)


def connect(db_path: str | Path = "./data/default_db") -> Connection:
    """Connect to an Akasic-Hybrid database instance."""
    return Connection(db_path)
