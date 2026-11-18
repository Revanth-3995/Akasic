import pytest

from akasic.storage.txn.mvcc import TransactionManager, WriteConflictError


def test_transaction_snapshot_isolation():
    tm = TransactionManager()

    # Txn 1 begins
    t1 = tm.begin()
    assert t1.status == "ACTIVE"

    # Txn 2 begins
    t2 = tm.begin()
    assert t2.snapshot_ts > t1.snapshot_ts

    # T1 writes entity 100
    tm.record_write(t1, 100)
    c1 = tm.commit(t1)
    assert t1.status == "COMMITTED"

    # T2 commits without conflicts (did not touch entity 100)
    tm.record_write(t2, 200)
    c2 = tm.commit(t2)
    assert c2 > c1


def test_write_conflict_first_committer_wins():
    tm = TransactionManager()

    # T1 and T2 run concurrently
    t1 = tm.begin()
    t2 = tm.begin()

    # Both write to same entity 500
    tm.record_write(t1, 500)
    tm.record_write(t2, 500)

    # T1 commits first -> succeeds
    tm.commit(t1)

    # T2 attempts to commit -> aborts with WriteConflictError
    with pytest.raises(WriteConflictError):
        tm.commit(t2)
    assert t2.status == "ABORTED"

