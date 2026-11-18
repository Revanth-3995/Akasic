import pytest
import numpy as np

from akasic.catalog.schema import TableDef, ColumnDef
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.vector.lsm import HNSWLSMTree
from akasic.planner.ecqo.prober import ECQOMicroProber


def test_ecqo_prober_estimation_and_momentum():
    np.random.seed(42)
    dim = 8
    n = 150

    cols = {
        "id": ColumnDef(name="id", data_type="int64", is_pk=True),
        "val": ColumnDef(name="val", data_type="float32"),
    }
    t_store = RelationalTableStore(TableDef(table_id=1, name="t", columns=cols))
    v_tree = HNSWLSMTree(dim=dim, metric="cosine", memtable_max_size=50)

    # Insert 150 vectors
    for i in range(n):
        v = np.random.randn(dim).astype(np.float32)
        # 80% of items have val > 50
        val = 90.0 if (i % 5 != 0) else 10.0
        t_store.insert({"id": i, "val": val}, commit_ts=100)
        v_tree.insert(v, entity_offset=i, lsn=i + 1)
    t_store.flush()

    prober = ECQOMicroProber(default_samples=30)
    query_vec = np.random.randn(dim).astype(np.float32)
    predicates = [("val", ">", 50.0, None)]

    # Round 1 probe
    res1 = prober.probe(v_tree, t_store, query_vec, predicates)
    assert res1.is_valid is True
    assert res1.sampled_nodes > 0
    assert 0.0 <= res1.sigma_l_hat <= 1.0
    assert res1.confidence_width > 0.0

    # Round 2 probe (verifies momentum refinement)
    res2 = prober.probe(v_tree, t_store, query_vec, predicates)
    assert res2.is_valid is True
    assert res2.learning_rate < res1.learning_rate

