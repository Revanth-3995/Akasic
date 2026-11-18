import pytest
from akasic.planner.recall.predictor import (
    DeclarativeRecallPredictor,
    SearchProgressState,
)


def test_declarative_recall_predictor_and_early_stop():
    predictor = DeclarativeRecallPredictor()

    # Early state: few distance computations, high queue updates
    early_state = SearchProgressState(
        kth_distance=0.85,
        distance_computations=15,
        nodes_visited=20,
        queue_updates_last_window=5,
        valid_candidates_seen=4,
    )
    r_early = predictor.estimate_recall(early_state, k=10)
    assert r_early < 0.60
    assert predictor.should_terminate(r_early, target_recall=0.95) is False

    # Advanced state: high effort, stabilized queue
    late_state = SearchProgressState(
        kth_distance=0.15,
        distance_computations=400,
        nodes_visited=300,
        queue_updates_last_window=0,
        valid_candidates_seen=25,
    )
    r_late = predictor.estimate_recall(late_state, k=10)
    assert r_late >= 0.95
    assert predictor.should_terminate(r_late, target_recall=0.95) is True

    # Adaptive interval check
    dt_early = predictor.compute_next_check_interval(r_early, target_recall=0.95)
    dt_late = predictor.compute_next_check_interval(0.90, target_recall=0.95)
    assert dt_early > dt_late

