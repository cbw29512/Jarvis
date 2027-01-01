"""Authenticated operator API for source review, lessons and assessments."""
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

class SourceInput(Input):
    source_type: Literal["manual","standard","repository","vendor_doc","web","correction"]
    title: str = Field(min_length=1, max_length=200)
    uri: str = Field(min_length=1, max_length=1000)
    version: str = Field(min_length=1, max_length=100)
    license: str = Field(min_length=1, max_length=120)
    checksum: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope: Literal["nucbox","macbookai","shared"]

class ReviewInput(Input):
    status: Literal["approved","rejected","retired"]
    note: str = Field(min_length=8, max_length=1000)

class LessonInput(Input):
    source_id: str = Field(min_length=36, max_length=36)
    title: str = Field(min_length=1, max_length=200)
    subject: str = Field(min_length=1, max_length=120)
    topic: str = Field(min_length=1, max_length=160)
    level: Literal["foundation","professional","advanced","expert"]
    content: str = Field(min_length=1, max_length=64000)
    version: str = Field(min_length=1, max_length=100)

class AssessmentInput(Input):
    agent_id: Literal["nucbox","macbookai"]
    model: str = Field(min_length=1, max_length=120)
    assessment_type: Literal["written","practical","teach_back"]
    score: float = Field(ge=0)
    max_score: float = Field(gt=0)
    evidence: str = Field(min_length=1, max_length=12000)

def learning_router(learning, operator):
    router = APIRouter(prefix="/v1/learning", tags=["learning"])

    @router.post("/sources", status_code=201)
    def register_source(body: SourceInput, owner: Annotated[str, Depends(operator)]):
        try:
            return learning.register_source(owner, **body.model_dump())
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @router.post("/sources/{source_id}/review")
    def review_source(source_id: str, body: ReviewInput, owner: Annotated[str, Depends(operator)]):
        try:
            result = learning.review_source(owner, source_id, body.status, body.note)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        if result is None:
            raise HTTPException(404, "Source not found")
        return result

    @router.post("/lessons", status_code=201)
    def add_lesson(body: LessonInput, owner: Annotated[str, Depends(operator)]):
        try:
            return learning.add_lesson(owner, **body.model_dump())
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @router.post("/lessons/{lesson_id}/review")
    def review_lesson(lesson_id: str, body: ReviewInput, owner: Annotated[str, Depends(operator)]):
        try:
            result = learning.review_lesson(owner, lesson_id, body.status, body.note)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        if result is None:
            raise HTTPException(404, "Lesson not found")
        return result

    @router.post("/lessons/{lesson_id}/assessments", status_code=201)
    def assess(lesson_id: str, body: AssessmentInput, owner: Annotated[str, Depends(operator)]):
        try:
            if learning.qualification(owner, lesson_id) is None:
                raise HTTPException(404, "Lesson not found")
            return learning.record_assessment(lesson_id, **body.model_dump())
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @router.get("/search")
    def search(owner: Annotated[str, Depends(operator)],
               q: Annotated[str, Query(min_length=1, max_length=500)],
               scope: Literal["nucbox","macbookai","shared"] = "nucbox",
               limit: Annotated[int, Query(ge=1, le=20)] = 5):
        try:
            return learning.search(owner, q, scope, limit)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @router.get("/lessons/{lesson_id}/qualification")
    def qualification(lesson_id: str, owner: Annotated[str, Depends(operator)]):
        result = learning.qualification(owner, lesson_id)
        if result is None:
            raise HTTPException(404, "Lesson not found")
        return result

    return router
