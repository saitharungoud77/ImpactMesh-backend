"""Inbox folders: drop a file into backend/data/inbox/<pipeline name>/ and it is checked automatically.

The scheduler calls scan() every 30 seconds. Each new file gets a quality report (status "waiting") and an
alert; nothing is loaded until a person approves it on the Pipelines page. Checked files move to processed/.
"""
import logging
import shutil

from app.core import db
from app.core.config import BACKEND_DIR
from app.monitoring import alerts
from app.pipeline import loader

log = logging.getLogger(__name__)
INBOX = BACKEND_DIR / "data" / "inbox"
TYPES = (".csv", ".xlsx", ".xls")


def folder(name: str):
    return INBOX / name


def scan() -> int:
    checked = 0
    for p in db.fetch_all("SELECT id, name FROM app.custom_pipelines WHERE watch_inbox"):
        box = folder(p["name"])
        box.mkdir(parents=True, exist_ok=True)
        for f in sorted(x for x in box.iterdir() if x.is_file() and x.suffix.lower() in TYPES):
            try:
                up = loader.check_file(p["id"], f.name, f.read_bytes())
                r = up["report"]
                alerts.add("warning" if r["bad_rows"] or not r["columns"]["ok"] else "info",
                           f"New file for {p['name']} is waiting for review",
                           f"{f.name}: {r['rows']} rows, {r['bad_rows']} with issues"
                           f"{'' if r['columns']['ok'] else ', columns changed'}. Approve it on the Pipelines page.")
                checked += 1
            except Exception as exc:  # noqa: BLE001 - one bad file must not stop the others
                log.warning("inbox file %s for %s failed: %s", f.name, p["name"], exc)
                alerts.add("warning", f"Could not check {f.name} for {p['name']}", str(exc)[:300])
            (box / "processed").mkdir(exist_ok=True)
            shutil.move(str(f), str(box / "processed" / f.name))
    return checked
