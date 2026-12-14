"""/api/assistant: the chat button on every signed-in page.

Answers questions about ImpactMesh and about the problems on the page the user is looking at.
"""
from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool

from app.schemas.requests import AssistantChat
from app.services import assistant

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.post("/chat")
async def chat(body: AssistantChat) -> dict:
    history = [m.model_dump() for m in body.messages]
    return await run_in_threadpool(assistant.chat, history, body.page, body.investigation_id)
