import pytest
import numpy as np

from akasic.catalog.schema import TableDef, ColumnDef
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.vector.lsm import HNSWLSMTree
from akasic.execution.operators.engine import (
    ScanOperator,
    VectorSearchOperator,
    HashJoinOperator,
    TopKOperator,
)
from akasic.execution.operators.sip import SIPContext


def test_scan_and_topk_operators():
    cols = {
        "id": ColumnDef(name="id", data_type="int64", is_pk=True),
        "score": ColumnDef(name="score", data_type="float32"),
    }
    t_def = TableDef(table_id=1, name="t_score", columns=cols)
    store = RelationalTableStore(t_def, row_group_size=50)

    for i in range(100):
        store.insert({"id": i, "score": float(i * 1.5)}, commit_ts=100)
    store.flush()

    scan = ScanOperator(store, predicates=[("score", ">", 50.0, None)])
    topk = TopKOperator(scan, k=5, sort_col="score", ascending=False)
    topk.open()

    batch = topk.next_batch()
    assert batch is not None
    assert batch.num_rows == 5
    # Max score should be at top
    assert batch.columns["score"][0] == 99 * 1.5
    topk.close()


def test_hash_join_operator():
    # Left table: vehicles (id, fleet_id)
    cols_v = {"id": ColumnDef(name="id", data_type="int64", is_pk=True), "fleet_id": ColumnDef(name="fleet_id", data_type="int64")}
    store_v = RelationalTableStore(TableDef(table_id=1, name="v", columns=cols_v))
    store_v.insert({"id": 1, "fleet_id": 10}, commit_ts=100)
    store_v.insert({"id": 2, "fleet_id": 20}, commit_ts=100)
    store_v.flush()

    # Right table: fleets (fleet_id, operator)
    cols_f = {"fleet_id": ColumnDef(name="fleet_id", data_type="int64", is_pk=True), "operator": ColumnDef(name="operator", data_type="string")}
    store_f = RelationalTableStore(TableDef(table_id=2, name="f", columns=cols_f))
    store_f.insert({"fleet_id": 10, "operator": "AlphaCorp"}, commit_ts=100)
    store_f.insert({"fleet_id": 30, "operator": "BetaTransit"}, commit_ts=100)
    store_f.flush()

    left_scan = ScanOperator(store_v)
    right_scan = ScanOperator(store_f)

    hj = HashJoinOperator(left=left_scan, right=right_scan, join_key="fleet_id")
    hj.open()
    batch = hj.next_batch()
    assert batch is not None
    assert batch.num_rows == 1
    assert batch.columns["id"][0] == 1
    assert batch.columns["right_operator"][0] == "AlphaCorp"
    hj.close()

