"""
10x Real-Stack Guided Tour Soak Test (PostgreSQL 17.4 + Neo4j 5.26 + Qdrant vs Simulated vs Akasic).
Writes audit evidence to docs/evidence/real_stack_soak.log.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import akasic.api.server.app as srv_app


from akasic.demo.catalog import compare_results

TOUR_CMDS = [
    "explore_tables",
    "rel_low_battery",
    "graph_can_reach",
    "vector_semantic_reports",
    "hybrid_predictive_safety",
    "unhappy_regime_a",
    "unhappy_regime_c",
    "recall_compare_tight",
]


def main() -> int:
    log_path = ROOT / "docs" / "evidence" / "real_stack_soak.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    def log(msg: str):
        print(msg, flush=True)
        lines.append(msg)

    t0 = time.perf_counter()
    pf = srv_app.demo_preflight()
    conns = srv_app.list_connectors()
    if not conns["real_stack_ready"]:
        log("[ERROR] Real stack (PG+Neo4j+Qdrant) is not ready.")
        log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return 1

    log("=== Real-Stack 10x Guided Tour Soak ===")
    log(f"Preflight ready={pf['ready']}, real_stack_ready={conns['real_stack_ready']}")

    max_step_ms = 0.0
    total_steps = 0
    for rnd in range(1, 11):
        r0 = time.perf_counter()
        for cmd_id in TOUR_CMDS:
            s0 = time.perf_counter()
            res = srv_app.demo_run(srv_app.DemoRunRequest(
                command_id=cmd_id,
                reps=1,
                baseline_mode="three_way",
            ))
            dt_ms = (time.perf_counter() - s0) * 1000.0
            max_step_ms = max(max_step_ms, dt_ms)
            total_steps += 1
            assert res["status"] == "success", f"round {rnd} cmd {cmd_id}: {res}"
            assert res["real_stack"]["supported"] is True, f"real_stack unsupported on {cmd_id}"
            assert res["result_match"]["matched"] is True, f"sim mismatch on {cmd_id}: {res['result_match']}"
            rmatch = compare_results(res["akasic"]["rows"], res["real_stack"]["rows"], res["category"])
            assert rmatch["matched"] is True, f"real mismatch on {cmd_id}: {rmatch}"
        r_ms = (time.perf_counter() - r0) * 1000.0
        log(f"Round {rnd:02d}/10: 8/8 3-way steps passed ({r_ms:.1f} ms)")

    # Verify 3x real mid-commit crash & reset parity
    for c_i in range(1, 4):
        cr = srv_app.demo_crash(srv_app.DemoCrashRequest(mode="real"))
        assert cr["entry"]["akasic"]["orphans_found"] == 0
        assert cr["entry"]["conventional"]["postgres_rows_committed"] == 1
        assert cr["entry"]["conventional"]["orphans_found"] == 1
        log(f"Real crash {c_i}/3: Akasic orphans=0, Real PG orphans=1 (no Neo4j/Qdrant)")

    rs = srv_app.demo_reset()
    assert rs["elapsed_ms"] < 10000.0
    log(f"Demo reset: {rs['elapsed_ms']:.1f} ms (<10000 ms OK)")

    total_s = time.perf_counter() - t0
    log(f"SUMMARY: total_steps={total_steps}, crashes=3, max_step_ms={max_step_ms:.1f}, total_s={total_s:.2f}")
    log("STATUS: ALL REAL-STACK SOAK CHECKS GREEN")
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
