"""
Crash Recovery and WAL Replay for Akasic-Hybrid.

Implements:
- CRC32 verification of WAL records
- Identification of committed transactions
- Idempotent replay of committed relational, graph, and vector records into fresh MemTables
- Graceful recovery from truncated tails and interrupted writes
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple
import numpy as np

from akasic.catalog.entity_id import unpack_entity_id
from akasic.catalog.schema import Catalog
from akasic.storage.graph.delta import EdgeDeltaBuffer
from akasic.storage.relational.store import RelationalTableStore, IntegrityError
from akasic.storage.vector.lsm import HNSWLSMTree
from akasic.storage.wal.wal import WALManager, WALRecord


@dataclass
class RecoveryStats:
    records_scanned: int
    committed_txns: int
    aborted_txns: int
    records_replayed: int
    max_lsn: int
    max_commit_ts: int = 0
    max_txn_id: int = 0


class RecoveryManager:
    def __init__(self, wal_manager: WALManager, catalog: Catalog):
        self.wal_manager = wal_manager
        self.catalog = catalog

    def recover(
        self,
        relational_stores: Dict[str, RelationalTableStore],
        graph_deltas: Dict[str, EdgeDeltaBuffer],
        vector_trees: Dict[str, HNSWLSMTree],
        from_checkpoint_lsn: int = 0,
    ) -> RecoveryStats:
        """
        Replay WAL records from checkpoint_lsn into fresh MemTables.
        """
        # Pass 1: Analysis pass to find committed transactions
        committed_txns: Set[int] = set()
        all_records: List[WALRecord] = []
        max_lsn = 0

        for rec in self.wal_manager.read_all_records():
            if rec.lsn < from_checkpoint_lsn:
                continue
            all_records.append(rec)
            if rec.lsn > max_lsn:
                max_lsn = rec.lsn
            if rec.op_type == "COMMIT":
                committed_txns.add(rec.txn_id)

        # Pass 2: Redo pass for committed records
        replayed_count = 0
        for rec in all_records:
            if rec.txn_id not in committed_txns:
                continue  # Discard uncommitted/aborted txn actions

            table_id, offset = unpack_entity_id(rec.entity_id) if rec.entity_id != 0 else (0, 0)
            table_def = self.catalog.get_table(table_id)
            tbl_name = rec.payload.get("table")
            if not table_def and tbl_name:
                table_def = self.catalog.get_table(tbl_name)

            if rec.store_tag == "REL":
                target_table = tbl_name or (table_def.name if table_def else None)
                store = relational_stores.get(target_table) if target_table else None
                if store is not None:
                    if rec.op_type == "INSERT_REL":
                        row_data = rec.payload.get("row", {})
                        try:
                            store.insert(row_data, commit_ts=rec.commit_ts)
                            replayed_count += 1
                        except IntegrityError:
                            # Idempotent replay: row already inserted or PK exists
                            pass
                    elif rec.op_type == "UPDATE_REL":
                        updates = rec.payload.get("updates", {})
                        target_off = rec.payload.get("offset", offset)
                        try:
                            if store.update_row(target_off, updates, commit_ts=rec.commit_ts) is not None:
                                replayed_count += 1
                        except IntegrityError:
                            pass
                    elif rec.op_type == "DELETE_REL":
                        target_off = rec.payload.get("offset", offset)
                        if store.delete_row(target_off, commit_ts=rec.commit_ts):
                            replayed_count += 1
            elif rec.store_tag == "GRAPH":
                rel_name = rec.payload.get("rel_table") or (table_def.name if table_def else None)
                delta = graph_deltas.get(rel_name) if rel_name else None
                if delta is not None:
                    if rec.op_type == "INSERT_EDGE":
                        src = rec.payload.get("src", 0)
                        dst = rec.payload.get("dst", 0)
                        e_id = rec.payload.get("edge_id", 0)
                        props = rec.payload.get("props", {})
                        delta.insert_edge(e_id, src, dst, props=props, commit_ts=rec.commit_ts)
                        replayed_count += 1
                    elif rec.op_type == "DELETE_EDGE":
                        e_id = rec.payload.get("edge_id", offset)
                        if delta.tombstone_edge(e_id, tombstone_ts=rec.commit_ts):
                            replayed_count += 1
            elif rec.store_tag == "VEC":
                idx_name = rec.payload.get("index_name") or rec.payload.get("index")
                tree = vector_trees.get(idx_name) if idx_name else None
                if tree is not None:
                    if rec.op_type == "INSERT_VEC":
                        vec = np.array(rec.payload.get("vector"), dtype=np.float32)
                        tree.insert(vec, entity_offset=offset, lsn=rec.lsn)
                        replayed_count += 1
                    elif rec.op_type == "DELETE_VEC":
                        tree.delete(entity_offset=offset)
                        replayed_count += 1

        all_txns = {r.txn_id for r in all_records if r.txn_id != 0}
        aborted_txns = len(all_txns - committed_txns)
        max_commit_ts = max((r.commit_ts for r in all_records if r.commit_ts < 0x7FFFFFFFFFFFFFFF), default=0)
        max_txn_id = max(all_txns, default=0)

        return RecoveryStats(
            records_scanned=len(all_records),
            committed_txns=len(committed_txns),
            aborted_txns=aborted_txns,
            records_replayed=replayed_count,
            max_lsn=max_lsn,
            max_commit_ts=max_commit_ts,
            max_txn_id=max_txn_id,
        )

