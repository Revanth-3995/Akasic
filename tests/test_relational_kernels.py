import pytest
import numpy as np

from akasic.storage.relational import kernels


def test_kernels_comparisons():
    arr = np.array([10, 20, 30, 40, 50], dtype=np.int32)
    
    np.testing.assert_array_equal(kernels.eval_equal(arr, 30), [False, False, True, False, False])
    np.testing.assert_array_equal(kernels.eval_not_equal(arr, 30), [True, True, False, True, True])
    np.testing.assert_array_equal(kernels.eval_lt(arr, 30), [True, True, False, False, False])
    np.testing.assert_array_equal(kernels.eval_lte(arr, 30), [True, True, True, False, False])
    np.testing.assert_array_equal(kernels.eval_gt(arr, 30), [False, False, False, True, True])
    np.testing.assert_array_equal(kernels.eval_gte(arr, 30), [False, False, True, True, True])


def test_kernels_between():
    arr = np.array([5.0, 15.0, 25.0, 35.0, 45.0], dtype=np.float32)
    mask = kernels.eval_between(arr, 15.0, 35.0)
    np.testing.assert_array_equal(mask, [False, True, True, True, False])


def test_kernels_in():
    arr = np.array(["available", "charging", "in_service", "offline"], dtype=object)
    mask = kernels.eval_in(arr, ["available", "offline"])
    np.testing.assert_array_equal(mask, [True, False, False, True])


def test_kernels_like_prefix():
    arr = np.array(["VIN-1001", "VIN-1002", "ENG-2001", "VIN-1003"], dtype=object)
    mask = kernels.eval_like_prefix(arr, "VIN-")
    np.testing.assert_array_equal(mask, [True, True, False, True])


def test_kernels_null_checks():
    null_bitmap = np.array([False, True, False, True, False], dtype=np.bool_)
    
    is_null_mask = kernels.eval_is_null(null_bitmap, 5)
    np.testing.assert_array_equal(is_null_mask, [False, True, False, True, False])

    is_not_null_mask = kernels.eval_is_not_null(null_bitmap, 5)
    np.testing.assert_array_equal(is_not_null_mask, [True, False, True, False, True])


def test_kernels_bitwise_logic():
    m1 = np.array([True, True, False, False], dtype=np.bool_)
    m2 = np.array([True, False, True, False], dtype=np.bool_)

    np.testing.assert_array_equal(kernels.bit_and(m1, m2), [True, False, False, False])
    np.testing.assert_array_equal(kernels.bit_or(m1, m2), [True, True, True, False])
    np.testing.assert_array_equal(kernels.bit_not(m1), [False, False, True, True])

    assert kernels.count_set_bits(m1) == 2
    indices = kernels.bitmask_to_indices(m1)
    np.testing.assert_array_equal(indices, [0, 1])

    reconstructed_mask = kernels.indices_to_bitmask(indices, 4)
    np.testing.assert_array_equal(reconstructed_mask, m1)

