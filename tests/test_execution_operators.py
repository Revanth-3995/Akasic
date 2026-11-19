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
    FilterOperator,
    ProjectOperator,
    AntiJoinOperator,
    IntersectOperator,
    AggregateOperator,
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


def test_filter_and_project_operators():
    cols = {
        "id": ColumnDef(name="id", data_type="int64", is_pk=True),
        "val": ColumnDef(name="val", data_type="int32"),
        "cat": ColumnDef(name="cat", data_type="string"),
    }
    store = RelationalTableStore(TableDef(table_id=1, name="t", columns=cols))
    for i in range(20):
        store.insert({"id": i, "val": i * 10, "cat": "even" if i % 2 == 0 else "odd"})
    store.flush()

    scan = ScanOperator(store)
    # Filter for val > 50 and cat == 'even'
    filt = FilterOperator(scan, predicates=[("val", ">", 50, None), ("cat", "=", "even", None)])
    proj = ProjectOperator(filt, columns=["id", "val"])
    proj.open()

    batch = proj.next_batch()
    assert batch is not None
    assert batch.num_rows == 7  # 60, 80, 100, 120, 140, 160, 180
    assert "cat" not in batch.columns
    assert "id" in batch.columns
    assert "val" in batch.columns
    assert int(batch.columns["val"][0]) == 60
    proj.close()


def test_anti_join_and_intersect_operators():
    cols_a = {"id": ColumnDef(name="id", data_type="int64", is_pk=True), "name": ColumnDef(name="name", data_type="string")}
    store_a = RelationalTableStore(TableDef(table_id=1, name="a", columns=cols_a))
    for i in range(1, 6):
        store_a.insert({"id": i, "name": f"A_{i}"})
    store_a.flush()

    cols_b = {"id": ColumnDef(name="id", data_type="int64", is_pk=True)}
    store_b = RelationalTableStore(TableDef(table_id=2, name="b", columns=cols_b))
    store_b.insert({"id": 2})
    store_b.insert({"id": 4})
    store_b.insert({"id": 6})
    store_b.flush()

    # AntiJoin: rows in A whose id not in B -> 1, 3, 5
    scan_a = ScanOperator(store_a)
    scan_b = ScanOperator(store_b)
    aj = AntiJoinOperator(left=scan_a, right=scan_b, join_key="id")
    aj.open()
    batch = aj.next_batch()
    assert batch is not None
    assert set(batch.columns["id"].tolist()) == {1, 3, 5}
    aj.close()

    # Intersect: rows in A whose id is in B -> 2, 4
    scan_a2 = ScanOperator(store_a)
    scan_b2 = ScanOperator(store_b)
    intersect = IntersectOperator(left=scan_a2, right=scan_b2, join_key="id")
    intersect.open()
    batch_i = intersect.next_batch()
    assert batch_i is not None
    assert set(batch_i.columns["id"].tolist()) == {2, 4}
    intersect.close()


def test_aggregate_operator():
    cols = {
        "dept": ColumnDef(name="dept", data_type="string"),
        "salary": ColumnDef(name="salary", data_type="float32"),
    }
    store = RelationalTableStore(TableDef(table_id=1, name="emp", columns=cols))
    store.insert({"dept": "Eng", "salary": 100.0})
    store.insert({"dept": "Eng", "salary": 200.0})
    store.insert({"dept": "Sales", "salary": 150.0})
    store.flush()

    # Global aggregate
    scan1 = ScanOperator(store)
    agg1 = AggregateOperator(scan1, aggregates={"salary": "AVG", "dept": "COUNT"})
    agg1.open()
    b1 = agg1.next_batch()
    assert b1 is not None
    assert b1.columns["avg_salary"][0] == 150.0
    assert b1.columns["count_dept"][0] == 3
    agg1.close()

    # Group by dept
    scan2 = ScanOperator(store)
    agg2 = AggregateOperator(scan2, aggregates={"salary": "SUM"}, group_by=["dept"])
    agg2.open()
    b2 = agg2.next_batch()
    assert b2 is not None
    assert b2.num_rows == 2
    depts = b2.columns["dept"].tolist()
    sums = b2.columns["sum_salary"].tolist()
    dept_map = dict(zip(depts, sums))
    assert dept_map["Eng"] == 300.0
    assert dept_map["Sales"] == 150.0
    agg2.close()


