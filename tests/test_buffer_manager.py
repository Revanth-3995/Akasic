import pytest
import numpy as np
import tempfile
from pathlib import Path

from akasic.storage.buffer_manager.pool import BufferManager, PAGE_SIZE


def test_buffer_pool_pin_unpin_and_eviction():
    with tempfile.TemporaryDirectory() as tmpdir:
        # Small pool of 3 frames
        bm = BufferManager(pool_size_frames=3, data_dir=tmpdir)

        # Pin pages 1, 2, 3
        f1 = bm.pin_page(1)
        f2 = bm.pin_page(2)
        f3 = bm.pin_page(3)

        assert bm.stats["page_misses"] == 3
        assert bm.stats["page_hits"] == 0

        # Unpin page 1
        bm.unpin_page(1)
        assert f1.pin_count == 0

        # Pin page 4 (causes eviction of unpinned page 1 via clock-sweep)
        f4 = bm.pin_page(4)
        assert bm.stats["evictions"] == 1
        assert 1 not in bm.page_table
        assert 4 in bm.page_table

        # Re-pin page 2 (hit)
        f2_again = bm.pin_page(2)
        assert bm.stats["page_hits"] == 1
        assert f2_again.pin_count == 2
        bm.unpin_page(2)
        bm.unpin_page(2)
        bm.unpin_page(3)
        bm.unpin_page(4)


def test_zero_copy_view():
    bm = BufferManager(pool_size_frames=4, copy_mode=False)
    frame = bm.pin_page(10)

    # Write 4 floats directly into frame data
    test_floats = np.array([1.23, 4.56, 7.89, 10.11], dtype=np.float32)
    frame.data[:test_floats.nbytes] = test_floats.tobytes()

    # Obtain zero-copy float view
    view = bm.get_float32_view(frame, offset_bytes=0, count=4)
    np.testing.assert_array_almost_equal(view, test_floats)

    # In zero-copy mode, modifying the frame modifies the view
    frame.data[:4] = np.array([99.99], dtype=np.float32).tobytes()
    assert np.isclose(view[0], 99.99)

    bm.unpin_page(10)


def test_hardware_calibration_and_sys_view():
    bm = BufferManager(pool_size_frames=5)
    bm.pin_page(1)
    bm.unpin_page(1)

    sys_frames = bm.get_sys_buffer_frames()
    assert len(sys_frames) == 1
    assert sys_frames[0]["page_id"] == 1

    calib = BufferManager.calibrate_hardware_state()
    assert "l3_saturation" in calib
    assert "mem_bandwidth_gbps" in calib
    assert 0.0 <= calib["l3_saturation"] <= 1.0

