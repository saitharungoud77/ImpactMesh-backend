"""Every /api request needs a signed-in user; writes need a reviewer, account changes an admin."""
from fastapi import HTTPException, Request

from app.auth import service

RANK = {"viewer": 0, "reviewer": 1, "admin": 2}
ADMIN_WRITES = ("/api/settings", "/api/sources", "/api/services", "/api/users")
VIEWER_WRITES = ("/api/assistant/chat", "/api/monitoring/alerts/read")


def required_role(method: str, path: str) -> str:
    """Viewers can look; reviewers can act (investigate, approve, load); admins manage sources, settings, users."""
    if path == "/api/users" or path.startswith("/api/users/"):
        return "admin"  # even reading the user list
    if method in ("GET", "HEAD", "OPTIONS") or path in VIEWER_WRITES:
        return "viewer"
    if path.endswith("/activate"):
        return "reviewer"  # switching the active source is everyday work
    if any(path == p or path.startswith(p + "/") for p in ADMIN_WRITES):
        return "admin"
    return "reviewer"


def token_of(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    if request.url.path.endswith("/events"):  # EventSource cannot send headers
        return request.query_params.get("token")
    return None


def authorize(request: Request) -> dict:
    token = token_of(request)
    user = service.user_for(token) if token else None
    if not user:
        raise HTTPException(401, "sign in first", headers={"WWW-Authenticate": "Bearer"})
    need = required_role(request.method, request.url.path)
    if RANK[user["role"]] < RANK[need]:
        raise HTTPException(403, f"your role ({user['role']}) cannot do this; it needs {need}")
    request.state.user = user
    return user


def actor(request: Request) -> str:
    """The signed-in username, recorded as the approver."""
    return request.state.user["username"]
