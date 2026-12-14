"""Users, sign-in sessions and the first admin. Tokens are random; only their SHA-256 is stored."""
import hashlib
import logging
import secrets
import time

from app.auth.passwords import check_strength, hash_password, verify_password
from app.core import db
from app.core.config import BACKEND_DIR, get_settings

log = logging.getLogger(__name__)
ROLES = ("viewer", "reviewer", "admin")
LOCK_AFTER, LOCK_SECONDS = 5, 300
_failures: dict[str, list[float]] = {}  # username -> recent failed sign-in times (in memory)

PUBLIC = "id, username, role, active, created_at, last_login"
BACKEND_SQL = BACKEND_DIR / "sql" / "app_schema.sql"


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _locked(username: str) -> bool:
    now = time.time()
    recent = [t for t in _failures.get(username, []) if now - t < LOCK_SECONDS]
    _failures[username] = recent
    return len(recent) >= LOCK_AFTER


def login(username: str, password: str) -> tuple[str, dict]:
    """Return (token, user). Raises PermissionError with one message for every failure."""
    name = username.strip().lower()
    if _locked(name):
        raise PermissionError("too many failed sign-ins; try again in 5 minutes")
    user = db.fetch_one("SELECT * FROM app.users WHERE username = %s", (name,))
    if not user or not user["active"] or not verify_password(password, user["password_hash"]):
        _failures.setdefault(name, []).append(time.time())
        raise PermissionError("wrong username or password")
    _failures.pop(name, None)
    token = secrets.token_urlsafe(32)
    hours = get_settings().session_hours
    db.execute("INSERT INTO app.sessions (token_hash, user_id, expires_at) "
               "VALUES (%s, %s, now() + make_interval(hours => %s))", (_digest(token), user["id"], hours))
    db.execute("UPDATE app.users SET last_login = now() WHERE id = %s", (user["id"],))
    db.execute("DELETE FROM app.sessions WHERE expires_at < now()")
    return token, {k: user[k] for k in ("id", "username", "role")}


def user_for(token: str) -> dict | None:
    return db.fetch_one("""SELECT u.id, u.username, u.role FROM app.sessions s JOIN app.users u ON u.id = s.user_id
                           WHERE s.token_hash = %s AND s.expires_at > now() AND u.active""", (_digest(token),))


def logout(token: str) -> None:
    db.execute("DELETE FROM app.sessions WHERE token_hash = %s", (_digest(token),))


def list_users() -> list[dict]:
    return db.fetch_all(f"SELECT {PUBLIC} FROM app.users ORDER BY username")


def create_user(username: str, password: str, role: str) -> dict:
    check_strength(password)
    name = username.strip().lower()
    if db.fetch_one("SELECT 1 FROM app.users WHERE username = %s", (name,)):
        raise ValueError(f"user {name} already exists")
    return db.fetch_one(f"INSERT INTO app.users (username, password_hash, role) VALUES (%s, %s, %s) "
                        f"RETURNING {PUBLIC}", (name, hash_password(password), role))


def update_user(user_id: int, actor_id: int, role: str | None, active: bool | None, password: str | None) -> dict:
    user = db.fetch_one("SELECT * FROM app.users WHERE id = %s", (user_id,))
    if not user:
        raise LookupError("user not found")
    if user_id == actor_id and (role not in (None, "admin") or active is False):
        raise ValueError("you cannot remove your own admin access")
    if password is not None:
        check_strength(password)
        db.execute("UPDATE app.users SET password_hash = %s WHERE id = %s", (hash_password(password), user_id))
    if active is False or password is not None:
        db.execute("DELETE FROM app.sessions WHERE user_id = %s", (user_id,))  # sign them out everywhere
    return db.fetch_one(f"UPDATE app.users SET role = COALESCE(%s, role), active = COALESCE(%s, active) "
                        f"WHERE id = %s RETURNING {PUBLIC}", (role, active, user_id))


def ensure_admin() -> None:
    """Create the admin named by ADMIN_USERNAME / ADMIN_PASSWORD when that account does not exist yet.

    An existing account is never changed here (its password stays); use `python -m app.auth.create_admin` to reset.
    """
    s = get_settings()
    name = s.admin_username.strip().lower()
    if db.fetch_one("SELECT 1 FROM app.users WHERE username = %s", (name,)):
        return
    if not s.admin_password:
        log.warning("admin %s does not exist: set ADMIN_PASSWORD in backend/.env and restart "
                    "(or run app.auth.create_admin)", name)
        return
    try:
        create_user(s.admin_username, s.admin_password, "admin")
    except ValueError as exc:  # a weak password must not stop the backend from starting
        log.error("admin not created: ADMIN_PASSWORD in backend/.env is too weak (%s); fix it and restart", exc)
        return
    log.info("created admin user %s from backend/.env", s.admin_username)
