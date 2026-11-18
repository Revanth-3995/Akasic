import pytest
import time
import numpy as np

from akasic.planner.gbdt.router import (
    GBDTStrategyRouter,
    RouterFeatures,
)


def test_router_inference_latency_under_2ms():
    router = GBDTStrategyRouter()
    feats = RouterFeatures(
        sigma_l_hat=0.35,
        ci_width=0.05,
        gls=0.2,
        sigma_g=0.30,
        num_pred_cols=1,
        k=10,
        target_recall=0.95,
    )

    # Warmup
    _ = router.route(feats)

    # Measure 50 routing iterations
    latencies = []
    for _ in range(50):
        t0 = time.perf_counter()
        decision = router.route(feats)
        lat = (time.perf_counter() - t0) * 1000.0
        latencies.append(lat)

    avg_lat = np.mean(latencies)
    p95_lat = np.percentile(latencies, 95)
    print(f"GBDT Router Avg Latency: {avg_lat:.4f} ms, p95: {p95_lat:.4f} ms")
    assert avg_lat < 2.0, f"Expected router inference < 2 ms, got {avg_lat} ms"


def test_router_extreme_regimes():
    router = GBDTStrategyRouter()

    # 1. Very restrictive selectivity (sigma_g = 0.01) -> Strategy A
    feats_a = RouterFeatures(
        sigma_l_hat=0.01,
        ci_width=0.02,
        gls=0.0,
        sigma_g=0.01,
        num_pred_cols=1,
        k=10,
    )
    dec_a = router.route(feats_a)
    assert dec_a.strategy == "A"

    # 2. Permissive selectivity (sigma_g = 0.40, GLS = 0) -> Strategy B
    feats_b = RouterFeatures(
        sigma_l_hat=0.40,
        ci_width=0.03,
        gls=0.0,
        sigma_g=0.40,
        num_pred_cols=1,
        k=10,
    )
    dec_b = router.route(feats_b)
    assert dec_b.strategy == "B"

    # 3. Strongly negative GLS (sparse neighborhood, gls = -2.0) -> Strategy C
    feats_c = RouterFeatures(
        sigma_l_hat=0.03,
        ci_width=0.04,
        gls=-2.0,
        sigma_g=0.20,
        num_pred_cols=1,
        k=10,
    )
    dec_c = router.route(feats_c)
    assert dec_c.strategy == "C"

