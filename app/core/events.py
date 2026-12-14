"""In-memory event log per investigation, streamed to the UI over SSE.

Agents call `publish` from any thread; the SSE route polls `since`.
Events are also persisted with the investigation when it finishes.
"""
import time
from collections import defaultdict
from threading import Lock

_events: dict[str, list[dict]] = defaultdict(list)
_lock = Lock()


def publish(inv_id: str, agent: str, kind: str, text: str, **data) -> None:
    with _lock:
        _events[inv_id].append({"seq": len(_events[inv_id]), "ts": time.time(),
                                "agent": agent, "kind": kind, "text": text, **data})


def since(inv_id: str, seq: int) -> list[dict]:
    with _lock:
        return list(_events.get(inv_id, [])[seq:])


def all_events(inv_id: str) -> list[dict]:
    return since(inv_id, 0)
