"""Shared request data and conservative retry policy."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

Capability = Literal["conversation", "engineering", "operations.health", "reasoning", "research", "creative_story", "artwork", "vision", "assembly", "test.echo"]
CAPABILITIES = frozenset(Capability.__args__)
# These are text/read-only requests. No production execution is enabled
# by default; production retries require an artifact-side idempotency contract.
RETRYABLE = frozenset({"conversation", "engineering", "operations.health", "research", "reasoning", "test.echo"})
MAX_ATTEMPTS = 2

class StrictModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

class Submission(StrictModel):
    request: str = Field(min_length=1, max_length=4000)
    idempotency_key: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    priority: int = Field(default=5, ge=0, le=9, strict=True)
    capability: Capability = "reasoning"

class Heartbeat(StrictModel):
    available: bool = Field(strict=True)
    ram_free_mib: int | None = Field(default=None, ge=0, strict=True)
    gpu_free_mib: int | None = Field(default=None, ge=0, strict=True)

class LeaseRequest(StrictModel):
    token: str = Field(min_length=32, max_length=128)

class Finish(LeaseRequest):
    state: Literal["succeeded", "failed"]
    payload: str = Field(min_length=1, max_length=12000)

class DocumentInput(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    source: str = Field(min_length=1, max_length=500)
    version: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=64000)


class KnowledgeQuery(StrictModel):
    query: str = Field(min_length=1, max_length=500)
