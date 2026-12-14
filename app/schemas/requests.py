"""Request bodies for the HTTP API."""
from typing import Literal

from pydantic import BaseModel, Field

Agent = Literal["database", "api", "pipeline"]


class InvestigationCreate(BaseModel):
    prompt: str = Field(min_length=5, max_length=4000)
    scope: list[Agent] = []


class Approval(BaseModel):
    approved_by: str = Field(default="", max_length=80)  # ignored: the signed-in user is recorded
    confirm: bool = Field(description="The reviewer ticked 'I reviewed this change'.")


class ServiceRegister(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9-]{2,40}$")
    base_url: str = Field(pattern=r"^https?://")


class SourceIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    host: str = Field(min_length=1, max_length=200)
    port: int = Field(5432, ge=1, le=65535)
    dbname: str = Field(min_length=1, max_length=63)
    username: str = Field(min_length=1, max_length=63)
    password: str = Field("", max_length=200)
    schema_: str = Field("public", alias="schema", pattern=r"^[A-Za-z_][A-Za-z0-9_$]{0,62}$")


class Chaos(BaseModel):
    latency_ms: int = Field(0, ge=0, le=5000)
    require_auth: bool = False
    drop_field: str | None = None


class LlmSettings(BaseModel):
    provider: Literal["ollama", "openai"]
    model: str | None = None
    openai_api_key: str | None = None


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class AssistantChat(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=30)
    page: str | None = Field(default=None, pattern=r"^[a-z-]{1,30}$")  # the page the chat was opened on
    investigation_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9-]{1,40}$")  # the one shown there


class ScheduleIn(BaseModel):
    source_id: int = Field(ge=0)
    agents: list[Agent] = Field(min_length=1)
    every_minutes: int = Field(60, ge=5, le=1440)
    drop_threshold: int = Field(5, ge=1, le=100)


class Toggle(BaseModel):
    enabled: bool


class CustomPipelineIn(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{2,40}$")
    source_id: int = Field(ge=0)
    target_table: str = Field(min_length=1, max_length=63)
    key_column: str = Field(min_length=1, max_length=63)
    columns: list[str] = Field(min_length=1, max_length=200)
    required: list[str] = []
    watch_inbox: bool = False


class LoadDecision(BaseModel):
    action: Literal["load_all", "load_clean", "fix_and_load", "reject"]
    approved_by: str = Field(default="", max_length=80)  # ignored: the signed-in user is recorded
    confirm: bool = False
    mapping: dict[str, str] | None = None  # file column -> pipeline column; default: the suggested mapping


Role = Literal["viewer", "reviewer", "admin"]


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=200)


class UserIn(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9._@+-]{2,59}$")  # a name or an email address
    password: str = Field(min_length=8, max_length=200)
    role: Role = "viewer"


class UserPatch(BaseModel):
    role: Role | None = None
    active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=200)
