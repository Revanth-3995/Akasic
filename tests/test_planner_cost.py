import pytest
from akasic.planner.cost_model.model import AnalyticalCostModel, HardwareCoefficients
from akasic.planner.cost_model.gls import compute_gls, compute_global_selectivity


def test_analytical_cost_model_calibration():
    coeffs = AnalyticalCostModel.calibrate(dim=16)
    assert 0.0 < coeffs.c_scan < 1.0
    assert 0.0 < coeffs.c_pred < 1.0
    assert coeffs.c_dist == 1.0

    model = AnalyticalCostModel(coeffs)
    assert model.coeffs.c_dist == 1.0


def test_cost_model_decisions_at_extremes():
    model = AnalyticalCostModel(HardwareCoefficients(c_scan=0.005, c_pred=0.015, c_dist=1.0))
    total_objects = 10000

    # Case 1: Very restrictive selectivity (sigma_g = 0.01) -> Strategy A should be cheapest
    best_restrictive, ests_res = model.choose_best_strategy(
        total_objects=total_objects,
        num_predicate_cols=1,
        sigma_g=0.01,
        sigma_l_hat=0.01,
        gls=0.0,
        k=10,
    )
    assert best_restrictive == "A"
    assert ests_res["A"].total_cost < ests_res["B"].total_cost

    # Case 2: Permissive selectivity (sigma_g = 0.50, sigma_l = 0.50) -> Strategy B should be cheaper than A
    best_permissive, ests_perm = model.choose_best_strategy(
        total_objects=total_objects,
        num_predicate_cols=1,
        sigma_g=0.50,
        sigma_l_hat=0.50,
        gls=0.0,
        k=10,
    )
    assert best_permissive in ("B", "C")
    assert ests_perm["B"].total_cost < ests_perm["A"].total_cost


def test_gls_computation():
    # Independent
    assert compute_gls(0.10, 0.10) == 0.0
    # Enriched (local 0.40 vs global 0.10) -> GLS = log2(4) = 2.0
    assert compute_gls(0.40, 0.10) == pytest.approx(2.0, abs=0.01)
    # Depleted (local 0.025 vs global 0.10) -> GLS = log2(0.25) = -2.0
    assert compute_gls(0.025, 0.10) == pytest.approx(-2.0, abs=0.01)

