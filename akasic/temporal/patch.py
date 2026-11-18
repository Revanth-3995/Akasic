"""
Temporal Sliding Window and AS-OF Patch Engine for Akasic-Hybrid.

Implements:
- Sliding window telemetry aggregation (mean, std, trend slope, max spike)
- Snapshot-isolated AS OF temporal travel
- Multi-variate time-series patch extraction for transformer and battery sensors
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np


@dataclass
class TelemetryRecord:
    timestamp: int
    entity_id: int
    values: Dict[str, float]


class TemporalPatchEngine:
    """
    Manages temporal time-series buffers and sliding window analysis.
    """

    def __init__(self, window_size_seconds: int = 3600):
        self.window_size_seconds = window_size_seconds
        # Map entity_id -> list of TelemetryRecord sorted by timestamp
        self.buffers: Dict[int, List[TelemetryRecord]] = {}

    def append(self, entity_id: int, timestamp: int, values: Dict[str, float]):
        if entity_id not in self.buffers:
            self.buffers[entity_id] = []
        self.buffers[entity_id].append(
            TelemetryRecord(timestamp=timestamp, entity_id=entity_id, values=values)
        )

    def get_as_of(
        self,
        entity_id: int,
        as_of_ts: int,
    ) -> Optional[TelemetryRecord]:
        """Retrieve most recent telemetry record as of specified snapshot timestamp."""
        records = self.buffers.get(entity_id, [])
        if not records:
            return None
        # Binary search or scan for latest record with ts <= as_of_ts
        best = None
        for r in records:
            if r.timestamp <= as_of_ts:
                best = r
            else:
                break
        return best

    def get_sliding_window_patch(
        self,
        entity_id: int,
        end_ts: int,
        duration_seconds: Optional[int] = None,
    ) -> List[TelemetryRecord]:
        """Extract all telemetry records in [end_ts - duration, end_ts]."""
        dur = duration_seconds or self.window_size_seconds
        start_ts = end_ts - dur
        records = self.buffers.get(entity_id, [])
        return [r for r in records if start_ts <= r.timestamp <= end_ts]

    def compute_window_aggregates(
        self,
        entity_id: int,
        end_ts: int,
        metric: str,
        duration_seconds: Optional[int] = None,
    ) -> Dict[str, float]:
        """
        Compute summary statistics (mean, std, min, max, linear slope trend)
        over the sliding window.
        """
        patch = self.get_sliding_window_patch(entity_id, end_ts, duration_seconds)
        if not patch:
            return {"mean": 0.0, "std": 0.0, "min": 0.0, "max": 0.0, "slope": 0.0, "count": 0.0}

        vals = np.array([r.values.get(metric, 0.0) for r in patch], dtype=np.float64)
        ts = np.array([r.timestamp for r in patch], dtype=np.float64)

        mean_val = float(np.mean(vals))
        std_val = float(np.std(vals))
        min_val = float(np.min(vals))
        max_val = float(np.max(vals))

        # Linear regression slope (rate of change per second)
        slope = 0.0
        if len(ts) >= 2 and (ts[-1] - ts[0]) > 0:
            norm_ts = ts - ts[0]
            cov = np.cov(norm_ts, vals)
            var_t = float(cov[0, 0])
            cov_tv = float(cov[0, 1])
            slope = float(cov_tv / var_t) if var_t > 1e-12 else 0.0

        return {
            "mean": round(mean_val, 4),
            "std": round(std_val, 4),
            "min": round(min_val, 4),
            "max": round(max_val, 4),
            "slope": round(slope, 6),
            "count": float(len(vals)),
        }

