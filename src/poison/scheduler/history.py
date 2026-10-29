"""I/O boundary for the pure scheduler's history snapshot."""

from poison.scheduler.plan import History
from poison.store import Store


def load_history(store: Store, day: str) -> History:
    # Session labels, unlike legacy event.day, are household civil dates.
    # This also sees manually started plans so an identical plan is not replayed.
    rows = store.conn.execute(
        "SELECT persona, session, event, ts_epoch FROM events "
        "WHERE session LIKE ? AND event IN "
        "('session_start', 'session_blocked', 'schedule_attempt')",
        (f"{day}#%",),
    ).fetchall()
    ran = frozenset((r["persona"], r["session"]) for r in rows if r["event"] == "session_start")
    handled = frozenset((r["persona"], r["session"]) for r in rows)
    epochs = [r["ts_epoch"] for r in rows if r["event"] == "schedule_attempt"]
    return History(
        ran=ran, blocked=handled - ran, last_scheduled_epoch=max(epochs) if epochs else None
    )
