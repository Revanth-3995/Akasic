"""
Unit tests for Temporal Sliding Windows, AS-OF Time-Travel, and Aggregates.
"""

import pytest

from akasic.temporal.patch import TemporalPatchEngine


def test_temporal_patch_append_and_as_of():
    engine = TemporalPatchEngine(window_size_seconds=900)  # 15 minutes
    entity_id = 42

    # Append 10 timestamped readings
    base_ts = 1000
    for i in range(10):
        engine.append(
            entity_id=entity_id,
            timestamp=base_ts + i * 60,
            values={"load_pct": float(50 + i * 2), "temperature_c": float(30 + i)},
        )

    # AS OF test: at base_ts + 150, latest record should be at base_ts + 120 (i=2)
    as_of_rec = engine.get_as_of(entity_id=entity_id, as_of_ts=base_ts + 150)
    assert as_of_rec is not None
    assert as_of_rec.timestamp == base_ts + 120
    assert as_of_rec.values["load_pct"] == 54.0

    # AS OF before any records -> None
    assert engine.get_as_of(entity_id=entity_id, as_of_ts=500) is None


def test_temporal_sliding_window_patch_and_aggregates():
    engine = TemporalPatchEngine(window_size_seconds=600)  # 10 minutes
    entity_id = 101

    base_ts = 2000
    # Append readings every 60 seconds
    for i in range(15):
        engine.append(
            entity_id=entity_id,
            timestamp=base_ts + i * 60,
            values={"cell_temp_c": float(25.0 + i * 1.5)},  # increasing trend
        )

    end_ts = base_ts + 14 * 60  # at minute 14
    # Sliding window of 300 seconds (5 minutes: minutes 9..14 -> 6 readings)
    patch = engine.get_sliding_window_patch(entity_id=entity_id, end_ts=end_ts, duration_seconds=300)
    assert len(patch) == 6

    # Aggregates
    stats = engine.compute_window_aggregates(
        entity_id=entity_id,
        end_ts=end_ts,
        metric="cell_temp_c",
        duration_seconds=300,
    )
    assert stats["count"] == 6.0
    assert stats["min"] == pytest.approx(25.0 + 9 * 1.5, abs=0.1)
    assert stats["max"] == pytest.approx(25.0 + 14 * 1.5, abs=0.1)
    assert stats["slope"] > 0.0  # upward slope
