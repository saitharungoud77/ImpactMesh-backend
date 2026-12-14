"""/api/auth (sign in / out) and /api/users (admin only, enforced by the guard)."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app.auth import service
from app.auth.guard import authorize, token_of
from app.schemas.requests import LoginIn, UserIn, UserPatch

router = APIRouter(prefix="/api/auth", tags=["auth"])
SignedIn = Annotated[dict, Depends(authorize)]
users = APIRouter(prefix="/api/users", tags=["users"], dependencies=[Depends(authorize)])


@router.post("/login")
async def login(body: LoginIn) -> dict:
    try:
        token, user = await run_in_threadpool(service.login, body.username, body.password)
    except PermissionError as exc:
        raise HTTPException(401, str(exc)) from None
    return {"token": token, "user": user}


@router.get("/me")
def me(user: SignedIn) -> dict:
    return user


@router.post("/logout")
def logout(request: Request, _: SignedIn) -> dict:
    service.logout(token_of(request) or "")
    return {"ok": True}


@users.get("")
def list_users() -> list[dict]:
    return service.list_users()


@users.post("")
async def create_user(body: UserIn) -> dict:
    try:
        return await run_in_threadpool(service.create_user, body.username, body.password, body.role)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@users.patch("/{user_id}")
async def update_user(user_id: int, body: UserPatch, request: Request) -> dict:
    try:
        return await run_in_threadpool(service.update_user, user_id, request.state.user["id"],
                                       body.role, body.active, body.password)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
