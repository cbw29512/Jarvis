"""The worker API authenticates a single named, scoped worker."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from .auth import matches
from .contracts import Heartbeat, LeaseRequest, Finish, KnowledgeQuery
from .store import Conflict


def worker_router(scheduler, grants, bearer, knowledge, learning=None):
    router = APIRouter(prefix="/v1/workers/{worker_id}")

    def authorize(worker_id: str, credentials: Annotated[
            HTTPAuthorizationCredentials | None, Depends(bearer)]):
        grant = grants.get(worker_id)
        if not grant or not credentials or not matches(credentials.credentials, grant.token):
            raise HTTPException(401, "Worker authentication required")
        return grant

    @router.post("/heartbeat")
    def heartbeat(worker_id: str, body: Heartbeat, grant: Annotated[object, Depends(authorize)]):
        ram_ok = grant.min_ram_mib == 0 or (
            body.ram_free_mib is not None and body.ram_free_mib >= grant.min_ram_mib)
        gpu_ok = grant.min_gpu_mib == 0 or (
            body.gpu_free_mib is not None and body.gpu_free_mib >= grant.min_gpu_mib)
        available = body.available and ram_ok and gpu_ok
        scheduler.heartbeat(worker_id, grant.capabilities, available,
                            body.ram_free_mib, body.gpu_free_mib)
        return {"available": available, "capabilities": sorted(grant.capabilities)}

    @router.post("/claim")
    def claim(worker_id: str, grant: Annotated[object, Depends(authorize)]):
        return scheduler.claim(worker_id, grant.capabilities, grant.min_ram_mib, grant.min_gpu_mib)

    @router.post("/tasks/{task_id}/renew")
    def renew(worker_id: str, task_id: UUID, body: LeaseRequest,
              _grant: Annotated[object, Depends(authorize)]):
        try:
            return scheduler.renew(worker_id, str(task_id), body.token)
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @router.post("/tasks/{task_id}/finish")
    def finish(worker_id: str, task_id: UUID, body: Finish,
               _grant: Annotated[object, Depends(authorize)]):
        try:
            return scheduler.finish(worker_id, str(task_id), body.token, body.state, body.payload)
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @router.post("/knowledge/search")
    def search_knowledge(worker_id: str, body: KnowledgeQuery,
                         grant: Annotated[object, Depends(authorize)]):
        if "research" not in grant.capabilities:
            raise HTTPException(403, "Knowledge search not granted")
        # Only operator-owned, explicitly ingested source text; no write route.
        return knowledge.search("operator", body.query, 5)

    @router.post("/learning/search")
    def search_lessons(worker_id: str, body: KnowledgeQuery,
                       grant: Annotated[object, Depends(authorize)]):
        if "research" not in grant.capabilities or learning is None:
            raise HTTPException(403, "Approved lesson search not granted")
        if worker_id not in {"nucbox", "macbookai"}:
            raise HTTPException(403, "Learning scope not assigned to this worker")
        return learning.search("operator", body.query, worker_id, 5)

    return router
