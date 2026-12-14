"""Shared plumbing for the ETL jobs: column aliases, the run record in app.etl_runs, and step logging."""
import csv
from pathlib import Path

from app.core import db
from app.core.config import get_settings
from app.pipeline.jobs import Job


def aliases(job: str) -> dict[str, str]:
    row = db.fetch_one("SELECT column_aliases FROM app.pipeline_config WHERE job = %s", (job,))
    return row["column_aliases"] if row else {}


def set_aliases(job: str, mapping: dict[str, str]) -> None:
    db.execute("""INSERT INTO app.pipeline_config (job, column_aliases) VALUES (%s, %s)
                  ON CONFLICT (job) DO UPDATE SET column_aliases = EXCLUDED.column_aliases, updated_at = now()""",
               (job, db.json(mapping)))


def source_path(job: Job) -> Path:
    return Path(get_settings().vendor_dir) / job.source_file


def read_csv(path: Path) -> tuple[list[str], list[dict]]:
    if not path.exists():
        raise FileNotFoundError(f"source file missing: {path.name}")
    with path.open(newline="") as fh:
        reader = csv.DictReader(fh)
        return list(reader.fieldnames or []), list(reader)


def start(job: Job) -> int:
    return db.fetch_one("INSERT INTO app.etl_runs (job, source_file, status) VALUES (%s, %s, 'running') RETURNING id",
                        (job.name, job.source_file))["id"]


def step(steps: list, name: str, status: str, detail: str) -> None:
    steps.append({"step": name, "status": status, "detail": detail})


def fail_step(steps: list, error: str) -> None:
    """Mark the first step that did not finish as failed."""
    done = {s["step"] for s in steps}
    failed = next((s for s in ("extract", "transform", "load", "quality_check") if s not in done), "quality_check")
    step(steps, failed, "failed", error)


def finish(run_id: int, status: str, rows_in: int, loaded: int, error: str | None, steps: list, diff: dict | None) -> dict:
    db.execute("""UPDATE app.etl_runs SET status = %s, rows_in = %s, rows_loaded = %s, error = %s, steps = %s,
                  schema_diff = %s, finished_at = now() WHERE id = %s""",
               (status, rows_in, loaded, error, db.json(steps), db.json(diff), run_id))
    return db.fetch_one("SELECT * FROM app.etl_runs WHERE id = %s", (run_id,))


def latest_runs(limit: int = 10) -> list[dict]:
    return db.fetch_all("SELECT * FROM app.etl_runs ORDER BY id DESC LIMIT %s", (limit,))
