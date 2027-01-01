"""Local-only coordinator; all live worker grants are disabled by default."""
import asyncio
import json
import logging
import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import __version__
from .auth import matches, parse_grants
from .contracts import Submission
from .dashboard_api import dashboard_router
from .knowledge import Knowledge
from .knowledge_api import knowledge_router
from .learning import Learning
from .learning_api import learning_router
from .scheduler import Scheduler
from .store import Conflict, TaskStore
from .worker_api import worker_router

LOG = logging.getLogger(__name__)


def create_app(db_path: Path, token: str, worker_config=None):
    grants = parse_grants(token, worker_config if worker_config is not None else {})
    store = TaskStore(db_path)
    scheduler = Scheduler(store)
    knowledge = Knowledge(store)
    learning = Learning(store)
    bearer = HTTPBearer(auto_error=False)

    async def recover_loop():
        while True:
            try:
                await asyncio.to_thread(scheduler.reap)
            except Exception:
                LOG.exception("Lease recovery cycle failed")
            await asyncio.sleep(2)

    @asynccontextmanager
    async def lifespan(_app):
        try:
            store.initialize()
            learning.initialize()
            LOG.info("Coordinator and learning storage ready")
        except Exception:
            LOG.exception("Coordinator storage initialization failed")
            raise
        recovery = asyncio.create_task(recover_loop())
        try:
            yield
        finally:
            recovery.cancel()
            await asyncio.gather(recovery, return_exceptions=True)

    app = FastAPI(title="JARVIS", version=__version__, lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)

    def operator(credentials: Annotated[
            HTTPAuthorizationCredentials | None, Depends(bearer)]):
        supplied = credentials.credentials if credentials else ""
        if not matches(supplied, token):
            raise HTTPException(401, "Authentication required",
                                headers={"WWW-Authenticate": "Bearer"})
        return "operator"

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": [
            {"loc": e["loc"], "type": e["type"]} for e in exc.errors()
        ]})

    @app.exception_handler(sqlite3.Error)
    async def storage_error(_request: Request, exc: sqlite3.Error):
        LOG.error("Database operation failed: %s", type(exc).__name__)
        return JSONResponse(status_code=503, content={"detail": "Storage unavailable"})

    @app.get("/health")
    def health():
        store.ping()
        return {"status": "ready", "version": __version__,
                "execution_enabled": bool(grants)}

    @app.post("/v1/tasks")
    def submit(body: Submission, response: Response,
               owner: Annotated[str, Depends(operator)]):
        try:
            task, created = store.submit(
                owner, body.idempotency_key, body.request, body.priority, body.capability
            )
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc
        response.status_code = 201 if created else 200
        return task

    @app.get("/v1/tasks")
    def list_tasks(owner: Annotated[str, Depends(operator)],
                   limit: Annotated[int, Query(ge=1, le=100)] = 25):
        return store.list(owner, limit)

    @app.get("/v1/tasks/{task_id}")
    def get_task(task_id: UUID, owner: Annotated[str, Depends(operator)]):
        task = store.get(owner, str(task_id))
        if task is None:
            raise HTTPException(404, "Task not found")
        return task

    @app.get("/v1/tasks/{task_id}/events")
    def get_events(task_id: UUID, owner: Annotated[str, Depends(operator)]):
        events = store.events(owner, str(task_id))
        if events is None:
            raise HTTPException(404, "Task not found")
        return events

    @app.get("/v1/workers")
    def workers(_owner: Annotated[str, Depends(operator)]):
        # The status of a revoked grant is not advertised as active.
        return [row for row in scheduler.status() if row["id"] in grants]

    app.include_router(dashboard_router())
    app.include_router(worker_router(scheduler, grants, bearer, knowledge, learning))
    app.include_router(knowledge_router(knowledge, operator))
    app.include_router(learning_router(learning, operator))
    return app


def from_env():
    try:
        return create_app(Path(os.environ["JARVIS_DB"]), os.environ["JARVIS_TOKEN"],
                          json.loads(os.environ.get("JARVIS_WORKERS", "{}")))
    except Exception:
        # Do not log configuration values: they may contain credentials.
        LOG.error("Coordinator environment configuration invalid")
        raise
