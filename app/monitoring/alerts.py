"""Alerts shown under the bell in the top bar: health drops, schema drift, paused pipeline runs."""
from app.core import db

LEVELS = ("info", "warning", "critical")


def add(level: str, title: str, message: str, investigation_id: str | None = None) -> None:
    db.execute("INSERT INTO app.alerts (level, title, message, investigation_id) VALUES (%s, %s, %s, %s)",
               (level if level in LEVELS else "info", title, message, investigation_id))


def recent(limit: int = 30) -> dict:
    rows = db.fetch_all("SELECT * FROM app.alerts ORDER BY id DESC LIMIT %s", (limit,))
    unread = db.fetch_one("SELECT count(*) AS n FROM app.alerts WHERE NOT read")["n"]
    return {"alerts": rows, "unread": unread}


def mark_read() -> None:
    db.execute("UPDATE app.alerts SET read = true WHERE NOT read")
