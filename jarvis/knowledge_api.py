"""Only the authenticated operator can add or search local source material."""
from typing import Annotated
from fastapi import APIRouter, Depends, Query, Response
from .contracts import DocumentInput


def knowledge_router(knowledge, operator):
    router = APIRouter(prefix="/v1/knowledge")

    @router.post("/documents")
    def add(body: DocumentInput, response: Response,
            owner: Annotated[str, Depends(operator)]):
        document, created = knowledge.add(owner, **body.model_dump())
        response.status_code = 201 if created else 200
        return document

    @router.get("/search")
    def search(owner: Annotated[str, Depends(operator)],
               q: Annotated[str, Query(min_length=1, max_length=500)],
               limit: Annotated[int, Query(ge=1, le=20)] = 5):
        return knowledge.search(owner, q, limit)

    return router
