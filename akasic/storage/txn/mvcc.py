"""
Multi-Version Concurrency Control (MVCC) and Transaction Manager for Akasic-Hybrid.

Implements:
- Monotonic timestamp oracle for snapshot timestamps and commit timestamps
- Snapshot Isolation (SI) with first-committer-wins write-conflict detection
- sys_transactions view tracking active, committed, and aborted transactions
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class TxnState(str, Enum):
    ACTIVE = "ACTIVE"
    VALIDATING = "VALIDATING"
    COMMITTING = "COMMITTING"
    COMMITTED = "COMMITTED"
    ABORTING = "ABORTING"
    ABORTED = "ABORTED"


class WriteConflictError(Exception):
    pass


@dataclass
class Transaction:
    txn_id: int
    snapshot_ts: int
    commit_ts: int | None = None
    status: str = TxnState.ACTIVE.value  # ACTIVE, VALIDATING, COMMITTING, COMMITTED, ABORTING, ABORTED
    isolation_level: str = "SNAPSHOT_ISOLATION"
    start_ts: float = field(default_factory=time.time)
    write_set: set[int] = field(default_factory=set)  # entity_ids modified in this txn
    ref_set: set[int] = field(default_factory=set)    # entity_ids read/referenced for FK/graph integrity
    state_history: list[str] = field(default_factory=lambda: [TxnState.ACTIVE.value])

    def transition(self, new_state: TxnState | str) -> None:
        state_val = new_state.value if isinstance(new_state, TxnState) else str(new_state)
        self.status = state_val
        self.state_history.append(state_val)


class TransactionManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._current_ts: int = 100
        self._next_txn_id: int = 1
        self.active_transactions: dict[int, Transaction] = {}
        self.committed_transactions: dict[int, Transaction] = {}
        # Entity ID -> commit timestamp of latest committer
        self._last_committed_write: dict[int, int] = {}

    def get_timestamp(self) -> int:
        with self._lock:
            self._current_ts += 1
            return self._current_ts

    def begin(self, isolation_level: str = "SNAPSHOT_ISOLATION") -> Transaction:
        """Begin a new transaction and assign snapshot timestamp."""
        with self._lock:
            txn_id = self._next_txn_id
            self._next_txn_id += 1
            self._current_ts += 1
            snapshot_ts = self._current_ts

            txn = Transaction(
                txn_id=txn_id,
                snapshot_ts=snapshot_ts,
                isolation_level=isolation_level,
            )
            self.active_transactions[txn_id] = txn
            return txn

    def record_write(self, txn: Transaction, entity_id: int):
        """Register entity ID in transaction write set."""
        txn.write_set.add(entity_id)

    def record_ref(self, txn: Transaction, entity_id: int):
        """Register referenced parent/endpoint entity ID for commit-time integrity check."""
        txn.ref_set.add(entity_id)

    def _validate_write_set(self, txn: Transaction) -> None:
        """Check write-write and referential-read conflicts under first-committer-wins."""
        for entity_id in txn.write_set:
            last_ts = self._last_committed_write.get(entity_id, 0)
            if last_ts > txn.snapshot_ts:
                txn.transition(TxnState.ABORTING)
                txn.transition(TxnState.ABORTED)
                self.active_transactions.pop(txn.txn_id, None)
                raise WriteConflictError(
                    f"Write conflict on entity {entity_id}: modified by concurrent transaction at ts {last_ts} > snapshot_ts {txn.snapshot_ts}"
                )
        for entity_id in txn.ref_set:
            last_ts = self._last_committed_write.get(entity_id, 0)
            if last_ts > txn.snapshot_ts:
                txn.transition(TxnState.ABORTING)
                txn.transition(TxnState.ABORTED)
                self.active_transactions.pop(txn.txn_id, None)
                raise WriteConflictError(
                    f"Referential integrity conflict on entity {entity_id}: referenced parent/endpoint modified at ts {last_ts} > snapshot_ts {txn.snapshot_ts}"
                )

    def validate_commit(self, txn: Transaction) -> bool:
        """Transition ACTIVE -> VALIDATING and check first-committer-wins conflicts."""
        with self._lock:
            if txn.status != TxnState.ACTIVE.value:
                raise ValueError(f"Cannot validate transaction {txn.txn_id} in state {txn.status}")
            txn.transition(TxnState.VALIDATING)
            self._validate_write_set(txn)
            return True

    def commit(self, txn: Transaction, commit_ts: int | None = None) -> int:
        """Commit transaction: ACTIVE -> VALIDATING -> COMMITTING -> COMMITTED."""
        with self._lock:
            if txn.status == TxnState.ACTIVE.value:
                txn.transition(TxnState.VALIDATING)
                self._validate_write_set(txn)
            elif txn.status != TxnState.VALIDATING.value:
                raise ValueError(f"Cannot commit transaction {txn.txn_id} in state {txn.status}")

            txn.transition(TxnState.COMMITTING)

            # Assign monotonic commit timestamp
            if commit_ts is None:
                self._current_ts += 1
                commit_ts = self._current_ts
            elif commit_ts > self._current_ts:
                self._current_ts = commit_ts
            txn.commit_ts = commit_ts

            # Update committed writes
            for entity_id in txn.write_set:
                self._last_committed_write[entity_id] = commit_ts

            txn.transition(TxnState.COMMITTED)
            self.active_transactions.pop(txn.txn_id, None)
            self.committed_transactions[txn.txn_id] = txn
            return commit_ts

    def abort(self, txn: Transaction):
        """Abort active or validating transaction: -> ABORTING -> ABORTED."""
        with self._lock:
            if txn.status in (TxnState.ACTIVE.value, TxnState.VALIDATING.value):
                txn.transition(TxnState.ABORTING)
                txn.transition(TxnState.ABORTED)
                self.active_transactions.pop(txn.txn_id, None)

    def advance_clocks(self, min_ts: int = 0, min_txn_id: int = 0):
        """Advance monotonic clocks past recovered WAL state on database reopen."""
        with self._lock:
            if min_ts < 0x7FFFFFFFFFFFFFFF and min_ts > self._current_ts:
                self._current_ts = int(min_ts)
            if min_txn_id >= self._next_txn_id:
                self._next_txn_id = int(min_txn_id) + 1

    def get_sys_transactions(self) -> list[dict[str, Any]]:
        """Return list of transactions for sys_transactions view."""
        with self._lock:
            records = []
            for t in list(self.active_transactions.values()) + list(self.committed_transactions.values())[-100:]:
                records.append({
                    "txn_id": t.txn_id,
                    "status": t.status,
                    "isolation_level": t.isolation_level,
                    "snapshot_ts": t.snapshot_ts,
                    "commit_ts": t.commit_ts,
                    "start_ts": t.start_ts,
                    "write_count": len(t.write_set),
                })
            return records

