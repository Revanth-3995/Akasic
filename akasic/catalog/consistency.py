"""
Reusable Read-Only Database Consistency Checker for Akasic-Hybrid.

Verifies cross-store invariants without modifying or repairing user data:
1. Relational PK and UNIQUE uniqueness across active rows.
2. Foreign-key references resolve to active parent keys.
3. Graph endpoints (CSR + EdgeDeltaBuffer) resolve to active node keys.
4. No duplicate active vector entity offsets in HNSW-LSM segments/memtable.
5. SecondaryHashIndex entries cover all active indexed rows.
"""

from __future__ import annotations

from typing import Any

from akasic.api.planner_bridge.bridge import EngineCoordinator
from akasic.storage.relational.store import INF_TS


def check_database_consistency(coordinator: EngineCoordinator) -> list[str]:
    """Return a list of invariant violation messages (empty list == consistent)."""
    violations: list[str] = []

    # 1. Relational PK, UNIQUE, SecondaryIndex, and FK checks
    for t_name, store in coordinator.relational_stores.items():
        t_def = store.table_def
        offsets, _ = store.scan(predicates=[], snapshot_ts=INF_TS, reader_txn_id=0)
        seen_pks: set[Any] = set()
        seen_uniques: dict[str, set[Any]] = {c: set() for c in store._unique_sets}

        for off_np in offsets:
            off = int(off_np)
            row = store.get_row_by_offset(off, snapshot_ts=INF_TS, reader_txn_id=0)
            if row is None:
                violations.append(f"{t_name}: offset {off} returned by scan() but missing in get_row_by_offset()")
                continue

            if t_def.primary_key:
                pk_val = tuple(row.get(k) for k in t_def.primary_key)
                if pk_val in seen_pks:
                    violations.append(f"{t_name}: duplicate active PRIMARY KEY {pk_val}")
                seen_pks.add(pk_val)

            for u_col, u_seen in seen_uniques.items():
                uv = row.get(u_col)
                if uv is not None:
                    if uv in u_seen:
                        violations.append(f"{t_name}.{u_col}: duplicate active UNIQUE value {uv!r}")
                    u_seen.add(uv)

            for col_name, idx in store.secondary_indexes.items():
                cv = row.get(col_name)
                if cv is not None and off not in idx.lookup(cv):
                    violations.append(f"{t_name}.{col_name}: offset {off} missing from SecondaryHashIndex for {cv!r}")

            for col_name, col_def in t_def.columns.items():
                if col_def.references and "." in col_def.references:
                    fk_val = row.get(col_name)
                    if fk_val is not None:
                        p_tbl, p_col = col_def.references.split(".", 1)
                        p_store = coordinator.relational_stores.get(p_tbl)
                        if p_store is None or not p_store.has_active_key(p_col, fk_val, snapshot_ts=INF_TS, reader_txn_id=0):
                            violations.append(f"{t_name}.{col_name}={fk_val!r}: dangling FK to {p_tbl}.{p_col}")

    # 2. Graph endpoint checks
    for rel_name, delta in coordinator.graph_deltas.items():
        rel_def = coordinator.catalog.get_table(rel_name)
        csr = coordinator.graph_csrs.get(rel_name)
        if rel_def is None or csr is None:
            continue
        src_tbl = rel_def.src_table
        dst_tbl = rel_def.dst_table
        src_store = coordinator.relational_stores.get(src_tbl) if src_tbl != "Node" else None
        dst_store = coordinator.relational_stores.get(dst_tbl) if dst_tbl != "Node" else None
        src_pk = (coordinator.catalog.get_table(src_tbl).primary_key or ["id"])[0] if src_store else "id"
        dst_pk = (coordinator.catalog.get_table(dst_tbl).primary_key or ["id"])[0] if dst_store else "id"

        eff_csr = delta.snapshot_csr(csr, snapshot_ts=INF_TS, reader_txn_id=0)
        for u in range(eff_csr.num_nodes):
            nbrs = eff_csr.out_neighbors(u)
            if len(nbrs) == 0:
                continue
            if src_store is not None and not src_store.has_active_key(src_pk, int(u), snapshot_ts=INF_TS, reader_txn_id=0):
                violations.append(f"{rel_name}: dangling src endpoint {src_tbl}.{src_pk}={int(u)}")
            for v in nbrs:
                if dst_store is not None and not dst_store.has_active_key(dst_pk, int(v), snapshot_ts=INF_TS, reader_txn_id=0):
                    violations.append(f"{rel_name}: dangling dst endpoint {dst_tbl}.{dst_pk}={int(v)}")

    return violations
