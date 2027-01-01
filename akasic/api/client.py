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

    def cursor(self) -> Cursor:
        """Create a new DBAPI cursor."""
        return Cursor(self)

    def session(self, session_id: Optional[str] = None) -> Session:
        """Create an independent transaction session sharing this database coordinator."""
        return Session(self, session_id=session_id)

    def execute(self, sql: str, params: Optional[Dict[str, Any]] = None, session_id: str = "default") -> QueryResult:
        """Parse and execute hybrid SQL/Cypher statement."""
        ast = self.parser.parse(sql)
        res = self.coordinator.execute_ast(ast, params=params, session_id=session_id)
        # Save updated catalog if DDL modified it
        if ast.query_type in ("CREATE_TABLE", "CREATE_REL_TABLE", "CREATE_INDEX"):
            self.coordinator.catalog.save(self.catalog_path)
        return res

    def close(self):
        self.coordinator.save_state()
        self.coordinator.wal_manager.close()
        self.coordinator.buffer_manager.flush_all()
        self.coordinator.catalog.save(self.catalog_path)


class Session:
    """Independent transaction session sharing an underlying Connection/EngineCoordinator."""

    def __init__(self, connection: Connection, session_id: Optional[str] = None):
        import uuid
        self.connection = connection
        self.session_id = session_id or f"sess_{uuid.uuid4().hex[:8]}"

    def execute(self, sql: str, params: Optional[Dict[str, Any]] = None) -> QueryResult:
        return self.connection.execute(sql, params=params, session_id=self.session_id)


class Cursor:
    """Python DBAPI 2.0 compatible cursor for Akasic-Hybrid."""

    def __init__(self, connection: Connection):
        self.connection = connection
        self._last_result: Optional[QueryResult] = None
        self._row_idx: int = 0

    @property
    def description(self) -> Optional[List[Tuple[str, None, None, None, None, None, None]]]:
        if self._last_result is None:
            return None
        return [(col, None, None, None, None, None, None) for col in self._last_result.columns]

    @property
    def rowcount(self) -> int:
        return self._last_result.total_count if self._last_result else -1

    def execute(self, sql: str, params: Optional[Dict[str, Any]] = None) -> Cursor:
        """Execute a query and store results for fetching."""
        self._last_result = self.connection.execute(sql, params=params)
        self._row_idx = 0
        return self

    def fetchone(self) -> Optional[Dict[str, Any]]:
        """Fetch the next row of a query result set."""
        if self._last_result is None or self._row_idx >= len(self._last_result.rows):
            return None
        row = self._last_result.rows[self._row_idx]
        self._row_idx += 1
        return row

    def fetchall(self) -> List[Dict[str, Any]]:
        """Fetch all remaining rows of a query result set."""
        if self._last_result is None:
            return []
        rows = self._last_result.rows[self._row_idx:]
        self._row_idx = len(self._last_result.rows)
        return rows

    def close(self):
        self._last_result = None


def connect(db_path: str | Path = "./data/default_db") -> Connection:
    """Connect to an Akasic-Hybrid database instance."""
    return Connection(db_path)
