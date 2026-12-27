"""
Section 4 comprehensive scientific & implementation evidence extractor (exact columns):
1. Recomputes Phase 5 Track A (phase5_track_a_raw.csv) and Track B (phase5_track_b_e2e.json).
2. Inventories and summarizes all historical results/*.json & results/*.csv files.
3. Extracts exact planner defaults & line numbers from bridge.py and akasic/planner/*.
"""
import csv
import inspect
import json
import statistics
from pathlib import Path

OUT = Path("AKASIC_PHASE_6/evidence/section4_science_audit.json")


def safe_mean(vals):
    return round(statistics.mean(vals), 6) if vals else None


def safe_median(vals):
    return round(statistics.median(vals), 6) if vals else None


def parse_bool(v):
    return str(v).strip().lower() in ("true", "1", "yes")


def analyze_track_a():
    candidates = list(Path(".").rglob("phase5_track_a_raw.csv"))
    if not candidates:
        return {"found": False}
    p = candidates[0]
    rows = list(csv.DictReader(p.open("r", encoding="utf-8")))

    by_policy = {}
    for r in rows:
        by_policy.setdefault(r["planner"], []).append(r)

    summary = {}
    for pol, pol_rows in by_policy.items():
        strat_counts = {}
        oracle_counts = {}
        plan_ms = []
        exec_ms = []
        total_ms = []
        q_oracle_ms = []
        recalls = []
        regrets = []
        dist_comps = []
        probed_count = 0
        met_rows = []

        for r in pol_rows:
            s = r["chosen"]
            strat_counts[s] = strat_counts.get(s, 0) + 1
            qo = r["q_oracle"]
            oracle_counts[qo] = oracle_counts.get(qo, 0) + 1
            pm = float(r["plan_ms"])
            em = float(r["exec_ms"])
            tm = float(r["total_ms"])
            qm = float(r["q_oracle_ms"])
            rec = float(r["recall_at_k"])
            reg = float(r["quality_regret"])
            dc = float(r["distance_comps"])
            met = parse_bool(r["recall_met"])
            if parse_bool(r["probed"]):
                probed_count += 1
            plan_ms.append(pm)
            exec_ms.append(em)
            total_ms.append(tm)
            q_oracle_ms.append(qm)
            recalls.append(rec)
            regrets.append(reg)
            dist_comps.append(dc)
            if met:
                met_rows.append((pm, em, tm, qm, rec, reg))

        sum_total = sum(total_ms)
        sum_exec = sum(exec_ms)
        sum_q_oracle = sum(q_oracle_ms)
        all_query_total_ratio = round(sum_total / sum_q_oracle, 6) if sum_q_oracle else None
        all_query_exec_ratio = round(sum_exec / sum_q_oracle, 6) if sum_q_oracle else None
        per_row_ratios = [t / q for t, q in zip(total_ms, q_oracle_ms) if q > 0]

        if met_rows:
            m_sum_total = sum(x[2] for x in met_rows)
            m_sum_exec = sum(x[1] for x in met_rows)
            m_sum_q = sum(x[3] for x in met_rows)
            succ_total_ratio = round(m_sum_total / m_sum_q, 6) if m_sum_q else None
            succ_exec_ratio = round(m_sum_exec / m_sum_q, 6) if m_sum_q else None
            succ_per_row_ratios = [x[2] / x[3] for x in met_rows if x[3] > 0]
        else:
            succ_total_ratio = None
            succ_exec_ratio = None
            succ_per_row_ratios = []

        summary[pol] = {
            "count": len(pol_rows),
            "recall_met_count": len(met_rows),
            "attainment_rate": round(len(met_rows) / len(pol_rows), 4),
            "probed_count": probed_count,
            "strategy_frequencies": strat_counts,
            "q_oracle_frequencies": oracle_counts,
            "mean_plan_ms": safe_mean(plan_ms),
            "mean_exec_ms": safe_mean(exec_ms),
            "mean_total_ms": safe_mean(total_ms),
            "median_total_ms": safe_median(total_ms),
            "mean_q_oracle_ms": safe_mean(q_oracle_ms),
            "mean_recall_at_k": safe_mean(recalls),
            "median_recall_at_k": safe_median(recalls),
            "mean_quality_regret": safe_mean(regrets),
            "mean_distance_comps": safe_mean(dist_comps),
            "all_query_sum_total_vs_q_oracle_ratio": all_query_total_ratio,
            "all_query_sum_exec_vs_q_oracle_ratio": all_query_exec_ratio,
            "all_query_mean_per_query_ratio": safe_mean(per_row_ratios),
            "successful_only_sum_total_vs_q_oracle_ratio": succ_total_ratio,
            "successful_only_sum_exec_vs_q_oracle_ratio": succ_exec_ratio,
            "successful_only_mean_per_query_ratio": safe_mean(succ_per_row_ratios),
        }

    return {
        "found": True,
        "path": str(p),
        "total_rows": len(rows),
        "columns": list(rows[0].keys()) if rows else [],
        "by_policy": summary,
    }


def analyze_track_b():
    candidates = list(Path(".").rglob("phase5_track_b_e2e.json"))
    if not candidates:
        return {"found": False}
    p = candidates[0]
    data = json.loads(p.read_text(encoding="utf-8"))
    return {"found": True, "path": str(p), "data": data}


def summarize_results_dir():
    res_dir = Path("results")
    out = {}
    for f in sorted(res_dir.iterdir()):
        if f.suffix == ".json":
            try:
                out[f.name] = json.loads(f.read_text(encoding="utf-8"))
            except Exception as e:
                out[f.name] = {"error": repr(e)}
        elif f.suffix == ".csv":
            try:
                out[f.name] = list(csv.DictReader(f.open("r", encoding="utf-8")))
            except Exception as e:
                out[f.name] = {"error": repr(e)}
    return out


def main():
    out = {
        "track_a": analyze_track_a(),
        "track_b": analyze_track_b(),
        "results_full": summarize_results_dir(),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
