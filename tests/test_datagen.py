import pytest
import numpy as np

from akasic.datagen.generator import CorrelatedWorkloadGenerator


def test_correlated_workload_generator():
    gen = CorrelatedWorkloadGenerator(num_objects=200, dim=16, num_clusters=4, random_seed=42)

    # Positive correlation
    ds_pos = gen.generate(rho=0.8)
    assert ds_pos.vectors.shape == (200, 16)
    assert len(ds_pos.attributes["battery_health_pct"]) == 200

    # Cluster 0 in positive correlation should have higher battery health on average
    c0_mask = ds_pos.cluster_labels == 0
    c_other_mask = ds_pos.cluster_labels != 0
    mean_c0 = np.mean(ds_pos.attributes["battery_health_pct"][c0_mask])
    mean_other = np.mean(ds_pos.attributes["battery_health_pct"][c_other_mask])
    assert mean_c0 > mean_other

    # Negative correlation
    ds_neg = gen.generate(rho=-0.8)
    c0_neg_mask = ds_neg.cluster_labels == 0
    c_other_neg_mask = ds_neg.cluster_labels != 0
    mean_neg_c0 = np.mean(ds_neg.attributes["battery_health_pct"][c0_neg_mask])
    mean_neg_other = np.mean(ds_neg.attributes["battery_health_pct"][c_other_neg_mask])
    assert mean_neg_c0 < mean_neg_other

