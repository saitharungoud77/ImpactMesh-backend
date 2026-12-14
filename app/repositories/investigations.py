"""Persistence for investigations and their fixes (schema "app")."""
from app.core import db


def create(prompt: str, scope: list[str]) -> str:
    row = db.fetch_one("""INSERT INTO app.investigations (id, prompt, scope)
                          VALUES ('INV-' || nextval('app.investigation_seq'), %s, %s) RETURNING id""",
                       (prompt, db.json(scope)))
    return row["id"]


def finish(inv_id: str, status: str, report: dict | None, events: list[dict]) -> None:
    db.execute("""UPDATE app.investigations SET status = %s, report = %s, events = %s, finished_at = now()
                  WHERE id = %s""", (status, db.json(report), db.json(events), inv_id))


def get(inv_id: str) -> dict | None:
    return db.fetch_one("SELECT * FROM app.investigations WHERE id = %s", (inv_id,))


def list_all() -> list[dict]:
    return db.fetch_all("""SELECT id, prompt, status, created_at, finished_at, saved_to_kb,
                                  report->'summary' AS summary,
                                  (SELECT count(*) FROM app.fixes f WHERE f.investigation_id = i.id
                                     AND f.status = 'applied') AS fixes_applied
                           FROM app.investigations i ORDER BY created_at DESC LIMIT 50""")


def set_validation(inv_id: str, validation: dict) -> None:
    db.execute("UPDATE app.investigations SET validation = %s WHERE id = %s", (db.json(validation), inv_id))


def mark_saved(inv_id: str) -> None:
    db.execute("UPDATE app.investigations SET saved_to_kb = true WHERE id = %s", (inv_id,))


def add_fixes(inv_id: str, fixes: list[dict]) -> None:
    with db.tx() as conn, conn.cursor() as cur:
        cur.executemany("""INSERT INTO app.fixes (id, investigation_id, seq, kind, title, finding_ids, code, rollback,
                                                  rationale, impact, params)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                        [(f"{inv_id}-F{i + 1}", inv_id, f["seq"], f["kind"], f["title"], db.json(f["finding_ids"]),
                          f["code"], f["rollback"], f["rationale"], f.get("impact"), db.json(f["params"]))
                         for i, f in enumerate(fixes)])


def fixes(inv_id: str) -> list[dict]:
    return db.fetch_all("SELECT * FROM app.fixes WHERE investigation_id = %s ORDER BY seq, id", (inv_id,))


def fix(fix_id: str) -> dict | None:
    return db.fetch_one("SELECT * FROM app.fixes WHERE id = %s", (fix_id,))


def approve(fix_id: str, user: str) -> None:
    db.execute("UPDATE app.fixes SET approved_by = %s, approved_at = now() WHERE id = %s", (user, fix_id))


def set_fix_result(fix_id: str, status: str, result: dict) -> None:
    db.execute("UPDATE app.fixes SET status = %s, result = %s WHERE id = %s", (status, db.json(result), fix_id))
