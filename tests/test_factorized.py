from hypothesis import given, settings
from hypothesis import strategies as st

from akasic.execution.factorized.tree import FactorizedNode


def test_factorized_representation_compression_and_equivalence():
    # 1 Vehicle -> 20 telemetry readings and 20 maintenance reports
    # Flat Cartesian product = 1 * 20 * 20 = 400 rows
    root = FactorizedNode(
        key_col="vehicle_id",
        key_val=101,
        attributes={"vin": "VIN-ABC-123", "status": "available"}
    )

    # Add 20 telemetry readings
    for i in range(20):
        t_node = FactorizedNode(
            key_col="telemetry_id",
            key_val=i,
            attributes={"soc_pct": float(80 + (i % 20)), "velocity_kmh": float(40 + i)}
        )
        root.add_child("telemetry", t_node)

    # Add 20 maintenance reports
    for j in range(20):
        m_node = FactorizedNode(
            key_col="report_id",
            key_val=j + 1000,
            attributes={"text": f"Routine battery diagnostic {j}"}
        )
        root.add_child("reports", m_node)

    # Node count in factorized tree = 1 parent + 20 + 20 = 41 nodes
    assert root.count_nodes() == 41
    # Flat tuple count = 20 * 20 = 400 rows
    assert root.count_flat_tuples() == 400

    # Unroll into flat rows
    flat_rows = root.unroll_tuples()
    assert len(flat_rows) == 400

    # Verify first and last rows
    assert flat_rows[0]["vehicle_id"] == 101
    assert flat_rows[0]["vin"] == "VIN-ABC-123"
    assert flat_rows[0]["telemetry_id"] == 0
    assert flat_rows[0]["report_id"] == 1000

    assert flat_rows[-1]["telemetry_id"] == 19
    assert flat_rows[-1]["report_id"] == 1019


@settings(max_examples=30, deadline=None)
@given(
    n_a=st.integers(min_value=1, max_value=8),
    n_b=st.integers(min_value=1, max_value=8),
)
def test_factorized_unroll_equals_cartesian_product_property(n_a, n_b):
    root = FactorizedNode(key_col="root_id", key_val=99)
    for i in range(n_a):
        root.add_child("branch_a", FactorizedNode(key_col="a_id", key_val=i))
    for j in range(n_b):
        root.add_child("branch_b", FactorizedNode(key_col="b_id", key_val=j))

    expected_tuples = n_a * n_b
    assert root.count_flat_tuples() == expected_tuples
    unrolled = root.unroll_tuples()
    assert len(unrolled) == expected_tuples

    # Check that every pair (i, j) exists exactly once
    pairs = {(r["a_id"], r["b_id"]) for r in unrolled}
    assert len(pairs) == expected_tuples


