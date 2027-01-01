"""Wake matching long polls and the outbox worker only after PostgreSQL commits."""

import asyncio
from collections import defaultdict
from contextlib import contextmanager
from threading import Lock

from sqlalchemy import event
from sqlalchemy.orm import Session

_lock = Lock()
_waiters = defaultdict(set)


@contextmanager
def listen(key):
    signal = asyncio.Event()
    listener = (asyncio.get_running_loop(), signal)
    with _lock:
        _waiters[key].add(listener)
    try:
        yield signal
    finally:
        with _lock:
            _waiters[key].discard(listener)
            if not _waiters[key]:
                del _waiters[key]


def changed(db, user_id):
    db.info.setdefault("notifications_changed", set()).add(user_id)


@event.listens_for(Session, "after_commit")
def committed(db):
    keys = db.info.pop("notifications_changed", set())
    if not keys:
        return
    with _lock:
        listeners = [listener for key in keys | {"outbox"} for listener in _waiters.get(key, ())]
    for loop, signal in listeners:
        try:
            loop.call_soon_threadsafe(signal.set)
        except RuntimeError:
            pass  # The subscriber already disconnected.


@event.listens_for(Session, "after_rollback")
def rolled_back(db):
    db.info.pop("notifications_changed", None)
