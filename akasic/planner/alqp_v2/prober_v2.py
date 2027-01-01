"""
Adaptive Probe Gating, Sequential Multi-Segment Micro-Probing, and
Query-, Snapshot-, and Generation-Aware Probe Cache (ALQP 2.0).
"""

from __future__ import annotations

import math
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any

import numpy as np

from akasic.planner.alqp_v2.cost_model_v2 import ScaleAwareCostModel
from akasic.planner.cost_model.gls import compute_gls
from akasic.storage.relational.store import INF_TS, RelationalTableStore
from akasic.storage.vector.hnsw import HNSWIndex
from akasic.storage.vector.lsm import HNSWLSMTree


@dataclass
class ProbeDecision:
    should_probe: bool
    reason: str
    budget: int
    expected_benefit_ms: float
    estimated_probe_cost_ms: float


@dataclass
class ProbeResultV2:
    sigma_l_hat: float
    ci_width: float
    samples_taken: int
    segments_probed: int
    overhead_ms: float
    probe_performed: bool
    probe_reason: str
    cache_status: str  # HIT | MISS | BYPASSED


class AdaptiveProberV2:
    """
    Adaptive progressive ECQO prober with:
    1. Cost-margin & Expected Value of Information (EVOI) probe gating.
    2. Progressive sampling schedule (8 -> 16 -> 32 -> 64) with Wilson score CI stopping.
    3. Multi-segment proportional sampling (MemTable + immutable segments).
    4. Bounded LRU cache keyed by (db_id, table, index, pred_fp, query_sig, snapshot_ts, generation).
    """

    def __init__(
        self,
        cost_model: ScaleAwareCostModel | None = None,
        gating_enabled: bool = True,
        cache_enabled: bool = True,
        max_cache_entries: int = 512,
        budget_schedule: tuple[int, ...] = (8, 16, 32, 64),
        ci_stop_width: float = 0.14,
        margin_skip_ratio: float = 0.30,
    ):
        self.cost_model = cost_model or ScaleAwareCostModel()
        self.gating_enabled = gating_enabled
        self.cache_enabled = cache_enabled
        self.max_cache_entries = max_cache_entries
        self.budget_schedule = budget_schedule
        self.ci_stop_width = ci_stop_width
        self.margin_skip_ratio = margin_skip_ratio
        self.cache: OrderedDict[tuple[Any, ...], tuple[float, float, int]] = OrderedDict()
        self.cache_hits = 0
        self.cache_misses = 0

    @staticmethod
    def _quantized_query_sig(query_vector: np.ndarray, bins: int = 8) -> tuple[int, ...]:
        v = np.asarray(query_vector, dtype=np.float32)
        if len(v) == 0:
            return ()
        step = max(1, len(v) // bins)
        pooled = [float(np.mean(v[i:i + step])) for i in range(0, min(len(v), step * bins), step)]
        return tuple(1 if x >= 0.0 else -1 for x in pooled)

    @staticmethod
    def _predicate_fp(predicates: list[tuple[str, str, Any, Any | None]]) -> str:
        if not predicates:
            return "__ALL__"
        return "|".join(f"{c}_{op}_{v}_{h}" for c, op, v, h in sorted(predicates, key=lambda x: str(x)))

    def decide_probe(
        self,
        total_objects: int,
        candidate_count: int,
        sigma_g: float,
        dim: int,
        M: int,
        ef_search: int,
        num_segments: int,
        num_pred_cols: int = 1,
        k: int = 10,
    ) -> ProbeDecision:
        if candidate_count <= 0:
            return ProbeDecision(False, "empty_candidate_set", 0, 0.0, 0.0)
        if not self.gating_enabled:
            return ProbeDecision(True, "gating_disabled", self.budget_schedule[-1], 0.0, 0.05)

        if total_objects <= 400 or candidate_count <= max(64, 4 * k):
            return ProbeDecision(
                False,
                f"small_candidate_set(cand={candidate_count},N={total_objects})",
                0,
                0.0,
                0.0,
            )

        # Estimate initial strategy costs assuming sigma_l == sigma_g
        _, costs = self.cost_model.estimate_all(
            total_objects=total_objects,
            candidate_count=candidate_count,
            sigma_l_hat=sigma_g,
            gls=0.0,
            dim=dim,
            num_pred_cols=num_pred_cols,
            M=M,
            ef_search=ef_search,
            num_segments=num_segments,
        )
        sorted_c = sorted(costs.values(), key=lambda c: c.total_cost_ms)
        best_c = sorted_c[0].total_cost_ms
        second_c = sorted_c[1].total_cost_ms
        margin_ratio = (second_c - best_c) / max(best_c, 1e-6)

        probe_est_ms = (self.budget_schedule[1] * (self.cost_model.us_per_hnsw_hop + self.cost_model.us_per_offset_lookup)) / 1000.0
        # Expected value of information: could probing flip A vs B/C enough to pay probe_est_ms?
        expected_benefit = max(0.0, min(second_c - best_c, best_c * 0.5)) - probe_est_ms

        if margin_ratio >= self.margin_skip_ratio and best_c <= probe_est_ms * 2.5:
            return ProbeDecision(
                False,
                f"clear_cost_margin(margin={margin_ratio:.2f},best={sorted_c[0].strategy})",
                0,
                expected_benefit,
                probe_est_ms,
            )
        if costs["A"].total_cost_ms < min(costs["B"].total_cost_ms, costs["C"].total_cost_ms) * 0.65:
            return ProbeDecision(
                False,
                f"exact_scoring_dominant(costA={costs['A'].total_cost_ms:.3f}ms)",
                0,
                expected_benefit,
                probe_est_ms,
            )

        return ProbeDecision(
            True,
            f"ambiguous_regime(margin={margin_ratio:.2f},cand={candidate_count})",
            self.budget_schedule[-1],
            expected_benefit,
            probe_est_ms,
        )

    @staticmethod
    def _wilson_ci_width(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
        if n <= 0:
            return 0.5, 1.0
        # Beta(1, 1) smoothed mean + Wilson half-width
        mean = (successes + 1.0) / (n + 2.0)
        p = successes / n
        denom = 1.0 + (z * z) / n
        half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
        return mean, min(1.0, 2.0 * half)

    @staticmethod
    def _row_matches_preds(row: dict[str, Any], predicates: list[tuple[str, str, Any, Any | None]]) -> bool:
        for col_name, op, val, high_val in predicates:
            r_val = row.get(col_name)
            if op == "IS NULL":
                if r_val is not None:
                    return False
                continue
            if op == "IS NOT NULL":
                if r_val is None:
                    return False
                continue
            if r_val is None:
                return False
            if op == "=" and r_val != val:
                return False
            elif op == "!=" and r_val == val:
                return False
            elif op == ">" and not (r_val > val):
                return False
            elif op == ">=" and not (r_val >= val):
                return False
            elif op == "<" and not (r_val < val):
                return False
            elif op == "<=" and not (r_val <= val):
                return False
            elif op == "BETWEEN" and not (val <= r_val <= high_val):
                return False
            elif op == "IN" and r_val not in (val or []):
                return False
        return True

    def _collect_segment_candidates(
        self,
        index: HNSWIndex,
        query_vector: np.ndarray,
        max_samples: int,
        snapshot_ts: int,
        reader_txn_id: int,
    ) -> list[int]:
        if index.enter_node is None or len(index) == 0 or max_samples <= 0:
            return []
        curr_ep = index.enter_node
        curr_dist = index._dist(query_vector, index.vectors[curr_ep])
        for lc in range(index.max_level, 0, -1):
            changed = True
            while changed:
                changed = False
                for nbr in index.graph[lc].get(curr_ep, []):
                    d = index._dist(query_vector, index.vectors[nbr])
                    if d < curr_dist:
                        curr_dist = d
                        curr_ep = nbr
                        changed = True
        visited: set[int] = {curr_ep}
        out: list[int] = []
        if index.is_node_visible(curr_ep, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id):
            out.append(index.node_to_offset[curr_ep])
        frontier: list[int] = [curr_ep]
        while frontier and len(out) < max_samples:
            nxt: list[int] = []
            for node in frontier:
                for nbr in index.graph[0].get(node, []):
                    if nbr not in visited:
                        visited.add(nbr)
                        nxt.append(nbr)
                        if index.is_node_visible(nbr, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id):
                            out.append(index.node_to_offset[nbr])
                            if len(out) >= max_samples:
                                break
                if len(out) >= max_samples:
                    break
            frontier = nxt
        return out

    def probe(
        self,
        vector_tree: HNSWLSMTree,
        table_store: RelationalTableStore,
        query_vector: np.ndarray,
        predicates: list[tuple[str, str, Any, Any | None]],
        total_objects: int,
        candidate_count: int,
        sigma_g: float,
        dim: int = 64,
        M: int = 16,
        ef_search: int = 50,
        k: int = 10,
        snapshot_ts: int = INF_TS,
        reader_txn_id: int = 0,
        db_id: str = "default",
        table_name: str = "default",
        index_name: str = "default",
        generation: int = 0,
    ) -> ProbeResultV2:
        t0 = time.perf_counter()
        num_segments = len(vector_tree.segments) + (1 if len(vector_tree.memtable) > 0 else 0)
        num_segments = max(1, num_segments)

        cache_key = (
            db_id,
            table_name,
            index_name,
            self._predicate_fp(predicates),
            self._quantized_query_sig(query_vector),
            snapshot_ts,
            generation,
        )
        if self.cache_enabled and reader_txn_id == 0 and cache_key in self.cache:
            self.cache.move_to_end(cache_key)
            s_hat, ci_w, segs = self.cache[cache_key]
            self.cache_hits += 1
            return ProbeResultV2(
                sigma_l_hat=s_hat,
                ci_width=ci_w,
                samples_taken=0,
                segments_probed=segs,
                overhead_ms=(time.perf_counter() - t0) * 1000.0,
                probe_performed=False,
                probe_reason="probe_cache_hit",
                cache_status="HIT",
            )

        decision = self.decide_probe(
            total_objects=total_objects,
            candidate_count=candidate_count,
            sigma_g=sigma_g,
            dim=dim,
            M=M,
            ef_search=ef_search,
            num_segments=num_segments,
            num_pred_cols=max(1, len(predicates)),
            k=k,
        )
        if not decision.should_probe:
            return ProbeResultV2(
                sigma_l_hat=sigma_g,
                ci_width=0.25,
                samples_taken=0,
                segments_probed=0,
                overhead_ms=(time.perf_counter() - t0) * 1000.0,
                probe_performed=False,
                probe_reason=decision.reason,
                cache_status="BYPASSED",
            )

        self.cache_misses += 1
        # Collect active segments + memtable weighted by size
        sources: list[tuple[HNSWIndex, int]] = []
        if len(vector_tree.memtable) > 0:
            sources.append((vector_tree.memtable.index, len(vector_tree.memtable)))
        for seg in vector_tree.segments:
            if len(seg.index) > 0:
                sources.append((seg.index, len(seg.index)))

        if not sources:
            return ProbeResultV2(
                sigma_l_hat=sigma_g,
                ci_width=0.5,
                samples_taken=0,
                segments_probed=0,
                overhead_ms=(time.perf_counter() - t0) * 1000.0,
                probe_performed=False,
                probe_reason="no_vector_segments",
                cache_status="BYPASSED",
            )

        max_b = self.budget_schedule[-1]
        total_src_len = sum(sz for _, sz in sources)
        per_seg_samples: list[list[int]] = []
        for idx_obj, sz in sources:
            alloc = max(2, int(round(max_b * (sz / max(1, total_src_len)))))
            per_seg_samples.append(
                self._collect_segment_candidates(idx_obj, query_vector, alloc, snapshot_ts, reader_txn_id)
            )

        # Interleave segment offsets proportionally so progressive batches reflect all segments
        interleaved: list[int] = []
        pos = 0
        while len(interleaved) < max_b:
            added = False
            for lst in per_seg_samples:
                if pos < len(lst):
                    interleaved.append(lst[pos])
                    added = True
                    if len(interleaved) >= max_b:
                        break
            if not added:
                break
            pos += 1

        valid_cnt = 0
        sampled_cnt = 0
        prev_strat: str | None = None
        stable_rounds = 0
        sigma_hat = sigma_g
        ci_w = 0.5

        for target_b in self.budget_schedule:
            while sampled_cnt < min(target_b, len(interleaved)):
                off = interleaved[sampled_cnt]
                sampled_cnt += 1
                row = table_store.get_row_by_offset(off, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id)
                if row is not None and self._row_matches_preds(row, predicates):
                    valid_cnt += 1
            if sampled_cnt == 0:
                break
            sigma_hat, ci_w = self._wilson_ci_width(valid_cnt, sampled_cnt)
            gls_cur = compute_gls(sigma_hat, sigma_g)
            cur_strat, _ = self.cost_model.estimate_all(
                total_objects=total_objects,
                candidate_count=candidate_count,
                sigma_l_hat=sigma_hat,
                gls=gls_cur,
                dim=dim,
                num_pred_cols=max(1, len(predicates)),
                M=M,
                ef_search=ef_search,
                num_segments=num_segments,
            )
            if cur_strat == prev_strat:
                stable_rounds += 1
            else:
                stable_rounds = 0
                prev_strat = cur_strat

            if ci_w <= self.ci_stop_width and stable_rounds >= 1:
                break
            if sampled_cnt >= len(interleaved):
                break

        if self.cache_enabled and reader_txn_id == 0:
            self.cache[cache_key] = (sigma_hat, ci_w, len(sources))
            if len(self.cache) > self.max_cache_entries:
                self.cache.popitem(last=False)

        return ProbeResultV2(
            sigma_l_hat=sigma_hat,
            ci_width=ci_w,
            samples_taken=sampled_cnt,
            segments_probed=len(sources),
            overhead_ms=(time.perf_counter() - t0) * 1000.0,
            probe_performed=True,
            probe_reason=decision.reason,
            cache_status="MISS",
        )

    def invalidate(self) -> None:
        self.cache.clear()
