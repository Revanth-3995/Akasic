"""
Schema and Catalog definitions for Akasic-Hybrid.

Supports:
- Node tables (relational scalar + vector columns)
- Relationship tables (src/dst pointers + edge property columns)
- Vector index configurations (dim, metric, M, ef_construction)
- JSON persistence and atomic reloading
"""

from __future__ import annotations
import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Optional, Any


@dataclass
class ColumnDef:
    name: str
    data_type: str  # int32, int64, float32, float64, string, bool, vector, timestamp
    nullable: bool = True
    is_pk: bool = False
    is_unique: bool = False
    references: Optional[str] = None  # e.g., "regions.id"
    check_expr: Optional[str] = None  # e.g., "battery_health_pct >= 0 AND battery_health_pct <= 100"


@dataclass
class VectorIndexDef:
    name: str
    table_name: str
    column_name: str
    dim: int
    metric: str = "cosine"  # "l2", "ip", "cosine"
    M: int = 16
    ef_construction: int = 100


@dataclass
class TableDef:
    table_id: int
    name: str
    columns: Dict[str, ColumnDef] = field(default_factory=dict)
    primary_key: List[str] = field(default_factory=list)
    unique_constraints: List[List[str]] = field(default_factory=list)
    is_relationship: bool = False
    src_table: Optional[str] = None
    dst_table: Optional[str] = None
    src_col: Optional[str] = None
    dst_col: Optional[str] = None
    vector_indexes: Dict[str, VectorIndexDef] = field(default_factory=dict)


class Catalog:
    def __init__(self):
        self.tables_by_id: Dict[int, TableDef] = {}
        self.tables_by_name: Dict[str, TableDef] = {}
        self.vector_indexes: Dict[str, VectorIndexDef] = {}
        self._next_table_id: int = 1

    def create_node_table(
        self,
        name: str,
        columns: List[ColumnDef],
        table_id: Optional[int] = None,
    ) -> TableDef:
        if name in self.tables_by_name:
            raise ValueError(f"Table '{name}' already exists in catalog.")
        
        t_id = table_id if table_id is not None else self._next_table_id
        if t_id >= self._next_table_id:
            self._next_table_id = t_id + 1

        col_dict = {c.name: c for c in columns}
        pks = [c.name for c in columns if c.is_pk]
        
        table = TableDef(
            table_id=t_id,
            name=name,
            columns=col_dict,
            primary_key=pks,
            is_relationship=False
        )
        self.tables_by_id[t_id] = table
        self.tables_by_name[name] = table
        return table

    def create_relationship_table(
        self,
        name: str,
        src_table: str,
        dst_table: str,
        src_col: str,
        dst_col: str,
        columns: List[ColumnDef],
        table_id: Optional[int] = None,
    ) -> TableDef:
        if name in self.tables_by_name:
            raise ValueError(f"Relationship table '{name}' already exists in catalog.")
        
        t_id = table_id if table_id is not None else self._next_table_id
        if t_id >= self._next_table_id:
            self._next_table_id = t_id + 1

        col_dict = {c.name: c for c in columns}
        pks = [c.name for c in columns if c.is_pk]

        table = TableDef(
            table_id=t_id,
            name=name,
            columns=col_dict,
            primary_key=pks,
            is_relationship=True,
            src_table=src_table,
            dst_table=dst_table,
            src_col=src_col,
            dst_col=dst_col
        )
        self.tables_by_id[t_id] = table
        self.tables_by_name[name] = table
        return table

    def create_vector_index(
        self,
        name: str,
        table_name: str,
        column_name: str,
        dim: int,
        metric: str = "cosine",
        M: int = 16,
        ef_construction: int = 100,
    ) -> VectorIndexDef:
        if name in self.vector_indexes:
            raise ValueError(f"Vector index '{name}' already exists.")
        if table_name not in self.tables_by_name:
            raise ValueError(f"Table '{table_name}' does not exist.")
        
        table = self.tables_by_name[table_name]
        if column_name not in table.columns:
            # Create column if not explicitly listed
            table.columns[column_name] = ColumnDef(name=column_name, data_type="vector")
        
        v_def = VectorIndexDef(
            name=name,
            table_name=table_name,
            column_name=column_name,
            dim=dim,
            metric=metric.lower(),
            M=M,
            ef_construction=ef_construction
        )
        self.vector_indexes[name] = v_def
        table.vector_indexes[name] = v_def
        return v_def

    def get_table(self, identifier: str | int) -> Optional[TableDef]:
        if isinstance(identifier, int):
            return self.tables_by_id.get(identifier)
        return self.tables_by_name.get(identifier)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "next_table_id": self._next_table_id,
            "tables": {t_name: asdict(t) for t_name, t in self.tables_by_name.items()},
            "vector_indexes": {v_name: asdict(v) for v_name, v in self.vector_indexes.items()}
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> Catalog:
        cat = cls()
        cat._next_table_id = data.get("next_table_id", 1)
        for t_name, t_data in data.get("tables", {}).items():
            cols = {c_name: ColumnDef(**c_dict) for c_name, c_dict in t_data.get("columns", {}).items()}
            v_idxs = {v_name: VectorIndexDef(**v_dict) for v_name, v_dict in t_data.get("vector_indexes", {}).items()}
            table = TableDef(
                table_id=t_data["table_id"],
                name=t_data["name"],
                columns=cols,
                primary_key=t_data.get("primary_key", []),
                unique_constraints=t_data.get("unique_constraints", []),
                is_relationship=t_data.get("is_relationship", False),
                src_table=t_data.get("src_table"),
                dst_table=t_data.get("dst_table"),
                src_col=t_data.get("src_col"),
                dst_col=t_data.get("dst_col"),
                vector_indexes=v_idxs
            )
            cat.tables_by_id[table.table_id] = table
            cat.tables_by_name[table.name] = table
            for v_name, v_def in v_idxs.items():
                cat.vector_indexes[v_name] = v_def
        return cat

    def save(self, filepath: str | Path):
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
        os.replace(tmp_path, path)

    @classmethod
    def load(cls, filepath: str | Path) -> Catalog:
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"Catalog file not found: {path}")
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)

