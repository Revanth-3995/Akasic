"""
Unified Write-Ahead Log (WAL) with Single LSN Sequence for Akasic-Hybrid.

Implements:
- Single durable append-only log covering Relational, Graph, and Vector stores
- Record format: (LSN, txn_id, op_type, entity_id, store_tag, payload, CRC32, commit_ts)
- CRC32 checksum generation and verification
- Configurable fsync on commit and group commit batching
"""

from __future__ import annotations

import json
import os
import struct
import zlib
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


class WALCorruptionError(Exception):
    """Raised when a complete WAL record fails CRC32 verification or is structurally corrupt."""
    pass


@dataclass
class WALRecord:
    lsn: int
    txn_id: int
    op_type: str       # BEGIN, COMMIT, ABORT, CHECKPOINT, INSERT_REL, UPDATE_REL, DELETE_REL, INSERT_EDGE, INSERT_VEC, DELETE_VEC
    entity_id: int
    store_tag: str     # REL, GRAPH, VEC, SYS
    payload: dict[str, Any]
    commit_ts: int = 0
    crc32: int = 0

    def compute_crc32(self) -> int:
        data_to_hash = f"{self.lsn}:{self.txn_id}:{self.op_type}:{self.entity_id}:{self.store_tag}:{self.commit_ts}:{json.dumps(self.payload, sort_keys=True)}"
        return zlib.crc32(data_to_hash.encode("utf-8")) & 0xFFFFFFFF

    def verify_crc32(self) -> bool:
        return self.compute_crc32() == self.crc32


class WALManager:
    def __init__(self, wal_path: str | Path, fsync_on_commit: bool = True):
        self.wal_path = Path(wal_path)
        self.wal_path.parent.mkdir(parents=True, exist_ok=True)
        self.fsync_on_commit = fsync_on_commit
        self._current_lsn: int = 0
        self._file_handle = open(self.wal_path, "a+b")
        try:
            self._init_lsn()
        except Exception:
            self._file_handle.close()
            raise

    def _init_lsn(self):
        # Scan file to determine current max LSN
        self._file_handle.seek(0)
        max_lsn = 0
        for rec in self.read_all_records():
            max_lsn = max(max_lsn, rec.lsn)
        self._current_lsn = max_lsn

    @property
    def current_lsn(self) -> int:
        return self._current_lsn

    def append(
        self,
        txn_id: int,
        op_type: str,
        entity_id: int,
        store_tag: str,
        payload: dict[str, Any],
        commit_ts: int = 0,
    ) -> WALRecord:
        """Append record with next monotonic LSN."""
        self._current_lsn += 1
        rec = WALRecord(
            lsn=self._current_lsn,
            txn_id=txn_id,
            op_type=op_type,
            entity_id=entity_id,
            store_tag=store_tag,
            payload=payload,
            commit_ts=commit_ts,
        )
        rec.crc32 = rec.compute_crc32()

        # Serialize record: [payload_length: 4 bytes] [record_bytes]
        serialized = json.dumps(asdict(rec)).encode("utf-8")
        header = struct.pack(">I", len(serialized))
        self._file_handle.write(header + serialized)
        self._file_handle.flush()

        if self.fsync_on_commit and op_type in ("COMMIT", "CHECKPOINT"):
            os.fsync(self._file_handle.fileno())

        return rec

    def flush(self):
        self._file_handle.flush()
        os.fsync(self._file_handle.fileno())

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def close(self):
        if hasattr(self, "_file_handle") and not self._file_handle.closed:
            self.flush()
            self._file_handle.close()

    def read_all_records(self) -> Iterator[WALRecord]:
        """Iterate over all records in the WAL file with CRC32 verification.

        A truncated partial record at EOF stops iteration cleanly (crash tail).
        A complete record that fails CRC32 verification or decoding raises WALCorruptionError.
        """
        self._file_handle.seek(0)
        while True:
            pos = self._file_handle.tell()
            header_bytes = self._file_handle.read(4)
            if len(header_bytes) == 0:
                break
            if len(header_bytes) < 4:
                # Truncated length header at end of file (crash tail)
                break
            length = struct.unpack(">I", header_bytes)[0]
            record_bytes = self._file_handle.read(length)
            if len(record_bytes) < length:
                # Truncated record at end of file (crash tail)
                break
            try:
                data = json.loads(record_bytes.decode("utf-8"))
                rec = WALRecord(**data)
            except Exception as exc:
                raise WALCorruptionError(
                    f"Corrupted WAL record payload at byte offset {pos}: {exc}"
                ) from exc

            if not rec.verify_crc32():
                raise WALCorruptionError(
                    f"CRC32 mismatch on WAL record LSN={rec.lsn} at byte offset {pos}"
                )
            yield rec
