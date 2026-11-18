import pytest
import numpy as np

from akasic.catalog.schema import TableDef, ColumnDef
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.vector.lsm import HNSWLSMTree
from akasic.execution.strategies.strategy_runners import (
    run_strategy_a_simd_prefilter,
    run_strategy_b_factorized_join,
    run_strategy_c_adaptive_navigation,
    run_exact_ground_truth,
)


def test_strategies_match_exact_filtered_search():
    np.random.seed(42)
    dim = 8
    n = 120
    k = 5

    # Relational setup
    cols = {
        "id": ColumnDef(name="id", data_type="int64", is_pk=True),
        "status": ColumnDef(name="status", data_type="string"),
        "battery_health_pct": ColumnDef(name="battery_health_pct", data_type="float32"),
    }
    table_store = RelationalTableStore(TableDef(table_id=1, name="vehicles", columns=cols), row_group_size=40)
    vec_tree = HNSWLSMTree(dim=dim, metric="cosine", memtable_max_size=30)

    vectors = np.random.randn(n, dim).astype(np.float32)
    all_offsets = np.arange(n, dtype=np.int64)

    for i in range(n):
        status_val = "available" if i % 2 == 0 else "charging"
        bat_val = float(70 + (i % 30))
        table_store.insert({
            "id": i,
            "status": status_val,
            "battery_health_pct": bat_val,
        }, commit_ts=100)
        vec_tree.insert(vectors[i], entity_offset=i, lsn=i + 1)
    table_store.flush()

    # Query: status = 'available' AND battery_health_pct > 85.0
    predicates = [
        ("status", "=", "available", None),
        ("battery_health_pct", ">", 85.0, None),
    ]
    query_vec = np.random.randn(dim).astype(np.float32)

    # Ground truth
    match_offsets, _ = table_store.scan(predicates=predicates, snapshot_ts=150)
    valid_set = set(match_offsets)
    assert len(valid_set) > 0

    ground_truth = run_exact_ground_truth(
        vectors=vectors,
        all_offsets=all_offsets,
        valid_offsets=valid_set,
        query=query_vec,
        k=k,
        metric="cosine",
    )
    assert len(ground_truth) == k
    gt_offsets = {off for _, off in ground_truth}

    # 1. Strategy A
    res_a = run_strategy_a_simd_prefilter(
        table_store=table_store,
        vector_tree=vec_tree,
        query_vector=query_vec,
        predicates=predicates,
        k=k,
        metric="cosine",
    )
    assert len(res_a.results) == k
    offsets_a = {off for _, off in res_a.results}
    # Strategy A is exact scan over survivors -> recall must be 1.0!
    assert offsets_a == gt_offsets

    # 2. Strategy B (Inline factorized join)
    res_b = run_strategy_b_factorized_join(
        table_store=table_store,
        vector_tree=vec_tree,
        query_vector=query_vec,
        predicates=predicates,
        k=k,
        ef_search=60,
    )
    assert len(res_b.results) == k
    for _, off in res_b.results:
        assert off in valid_set

    # 3. Strategy C (Adaptive local navigation)
    res_c = run_strategy_c_adaptive_navigation(
        table_store=table_store,
        vector_tree=vec_tree,
        query_vector=query_vec,
        predicates=predicates,
        k=k,
        ef_search=60,
        heuristic="blind_two_hop",
    )
    assert len(res_c.results) == k
    for _, off in res_c.results:
        assert off in valid_set

