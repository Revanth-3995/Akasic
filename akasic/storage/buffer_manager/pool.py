"""
Unified Buffer Manager and Page Pool for Akasic-Hybrid.

Implements:
- 8 KB page frames serving Column Chunks, CSR pages, and HNSW Node pages
- Clock-sweep (second-chance) eviction policy
- Pin count tracking and dirty page management
- Zero-copy np.frombuffer direct views over pinned frames
- Copy-mode toggle for zero-copy vs copy ablation benchmarks
- Telemetry view sys_buffer_frames and hardware calibration (psutil)
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import psutil

PAGE_SIZE = 8192  # 8 KB standard database page


@dataclass
class BufferFrame:
    frame_id: int
    page_id: int | None = None
    pin_count: int = 0
    is_dirty: bool = False
    ref_bit: bool = False
    last_access_ts: float = field(default_factory=time.time)
    data: bytearray = field(default_factory=lambda: bytearray(PAGE_SIZE))


class BufferManager:
    def __init__(
        self,
        pool_size_frames: int = 512,  # 512 * 8KB = 4MB default test pool
        data_dir: str | Path | None = None,
        copy_mode: bool = False,
    ):
        self.pool_size = pool_size_frames
        self.data_dir = Path(data_dir) if data_dir else None
        if self.data_dir:
            self.data_dir.mkdir(parents=True, exist_ok=True)
        self.copy_mode = copy_mode

        self._lock = threading.Lock()
        self.frames: list[BufferFrame] = [BufferFrame(frame_id=i) for i in range(pool_size_frames)]
        # Map page_id -> frame_id
        self.page_table: dict[int, int] = {}
        self._clock_hand: int = 0
        self._next_page_id: int = 1

        # Stats
        self.stats = {
            "page_hits": 0,
            "page_misses": 0,
            "evictions": 0,
            "bytes_read": 0,
            "bytes_written": 0,
        }

    @property
    def total_accesses(self) -> int:
        return self.stats["page_hits"] + self.stats["page_misses"]

    @property
    def hit_rate(self) -> float:
        total = self.total_accesses
        return (self.stats["page_hits"] / total) if total > 0 else 0.0

    def allocate_page(self) -> int:
        """Allocate a new unique page_id."""
        with self._lock:
            while (
                self._next_page_id in self.page_table
                or (self.data_dir is not None and (self.data_dir / f"page_{self._next_page_id}.bin").exists())
            ):
                self._next_page_id += 1
            pid = self._next_page_id
            self._next_page_id += 1
            return pid

    def pin_page(self, page_id: int) -> BufferFrame:
        """Pin a page into the buffer pool. Evicts via clock-sweep if pool is full."""
        with self._lock:
            if page_id in self.page_table:
                # Buffer Hit
                self.stats["page_hits"] += 1
                frame_idx = self.page_table[page_id]
                frame = self.frames[frame_idx]
                frame.pin_count += 1
                frame.ref_bit = True
                frame.last_access_ts = time.time()
                return frame

            # Buffer Miss
            self.stats["page_misses"] += 1
            frame_idx = self._find_victim_frame()
            frame = self.frames[frame_idx]

            # If victim had an existing page, evict it
            if frame.page_id is not None:
                self.stats["evictions"] += 1
                if frame.is_dirty:
                    self._flush_frame_to_disk(frame)
                del self.page_table[frame.page_id]

            # Load page into frame
            frame.page_id = page_id
            frame.pin_count = 1
            frame.is_dirty = False
            frame.ref_bit = True
            frame.last_access_ts = time.time()
            self._load_page_from_disk(frame)
            self.page_table[page_id] = frame_idx
            return frame

    def unpin_page(self, page_id: int, is_dirty: bool = False):
        """Unpin a page, optionally marking it dirty."""
        with self._lock:
            if page_id not in self.page_table:
                return
            frame_idx = self.page_table[page_id]
            frame = self.frames[frame_idx]
            if frame.pin_count > 0:
                frame.pin_count -= 1
            if is_dirty:
                frame.is_dirty = True

    def _find_victim_frame(self) -> int:
        """Clock-sweep (Second-Chance) replacement algorithm."""
        attempts = 0
        max_attempts = self.pool_size * 2
        while attempts < max_attempts:
            frame = self.frames[self._clock_hand]
            if frame.pin_count == 0:
                if frame.ref_bit:
                    frame.ref_bit = False
                else:
                    victim = self._clock_hand
                    self._clock_hand = (self._clock_hand + 1) % self.pool_size
                    return victim
            self._clock_hand = (self._clock_hand + 1) % self.pool_size
            attempts += 1

        # If all frames are pinned, raise exception
        raise RuntimeError("Buffer pool exhausted: all frames are currently pinned.")

    def _load_page_from_disk(self, frame: BufferFrame):
        page_id = frame.page_id
        self.stats["bytes_read"] += PAGE_SIZE
        if self.data_dir and page_id is not None:
            page_file = self.data_dir / f"page_{page_id}.bin"
            if page_file.exists():
                with open(page_file, "rb") as f:
                    content = f.read(PAGE_SIZE)
                    frame.data[:len(content)] = content
                    return
        # If no disk file, zero out memory
        frame.data[:] = b"\x00" * PAGE_SIZE

    def _flush_frame_to_disk(self, frame: BufferFrame):
        if self.data_dir and frame.page_id is not None:
            page_file = self.data_dir / f"page_{frame.page_id}.bin"
            with open(page_file, "wb") as f:
                f.write(frame.data)
            self.stats["bytes_written"] += PAGE_SIZE
        frame.is_dirty = False

    def flush_all(self):
        with self._lock:
            for frame in self.frames:
                if frame.page_id is not None and frame.is_dirty:
                    self._flush_frame_to_disk(frame)

    def get_float32_view(
        self,
        frame: BufferFrame,
        offset_bytes: int = 0,
        count: int = -1,
    ) -> np.ndarray:
        """
        Zero-copy view over pinned frame data.
        If self.copy_mode is True, makes an explicit copy for benchmarking comparison.
        """
        arr = np.frombuffer(frame.data, dtype=np.float32, count=count, offset=offset_bytes)
        if self.copy_mode:
            return arr.copy()
        return arr

    def get_sys_buffer_frames(self) -> list[dict[str, Any]]:
        """Return inspectable view of buffer frames for dashboard/telemetry."""
        with self._lock:
            rows = []
            for f in self.frames:
                if f.page_id is not None:
                    rows.append({
                        "frame_id": f.frame_id,
                        "page_id": f.page_id,
                        "pin_count": f.pin_count,
                        "is_dirty": f.is_dirty,
                        "ref_bit": f.ref_bit,
                        "last_access_ts": f.last_access_ts,
                    })
            return rows

    @staticmethod
    def calibrate_hardware_state() -> dict[str, float]:
        """
        Sample CPU cache pressure and memory bandwidth indicators using psutil.
        Used to populate hardware_snapshots.
        """
        cpu_pct = psutil.cpu_percent(interval=None) / 100.0
        vm = psutil.virtual_memory()
        mem_pct = vm.percent / 100.0
        # Estimate L3-saturation proxy based on memory load and CPU active percent
        l3_proxy = float(np.clip(0.4 * cpu_pct + 0.6 * mem_pct, 0.05, 0.98))
        # Proxy memory bandwidth in GB/s
        mem_bandwidth = float(np.clip(25.0 * (1.0 - l3_proxy * 0.5), 5.0, 40.0))
        return {
            "l3_saturation": l3_proxy,
            "mem_bandwidth_gbps": mem_bandwidth,
            "ram_used_pct": vm.percent,
        }

