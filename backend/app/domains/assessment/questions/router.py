"""Session-scoped candidate question endpoints (CAST-26).

Reads the pinned released question set with drafts, progress, and server
time, and saves one answer draft against its optimistic per-question
revision. Authentication is required; membership is not (the candidate need
not belong to the workspace). Mutating routes pass the shared-origin CSRF
check. The response never carries another account's data.
"""

from __future__ import annotations

import sqlite3
from typing import Annotated, List, Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.auth import AuthContext
from backend.app.core.deps import (
    current_principal,
    get_connection,
    require_same_origin,
)
from backend.app.domains.assessment.questions import service

router = APIRouter(tags=["assessment"])


class AssessmentModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AnswerIn(AssessmentModel):
    revision: int = Field(ge=0, le=1000000)
    kind: Literal["written", "choice"]
    text: Optional[Annotated[str, Field(max_length=10000)]] = None
    choice_id: Optional[Annotated[str, Field(min_length=1, max_length=200)]] = None


class ChoiceOut(BaseModel):
    id: str
    label: str


class QuestionDraftOut(BaseModel):
    kind: str
    text: Optional[str]
    choice_id: Optional[str]
    revision: int
    updated_at: str


class CandidateQuestionOut(BaseModel):
    id: str
    position: int
    question_type: str
    prompt: str
    points_max: int
    requirements: str
    answer_kind: str
    choices: Optional[List[ChoiceOut]]
    draft: Optional[QuestionDraftOut]


class ProgressOut(BaseModel):
    answered: int
    total: int


class QuestionsSetOut(BaseModel):
    session_id: str
    assessment_id: str
    title: str
    description: str
    duration_minutes: Optional[int]
    server_time: str
    deadline: Optional[str]
    submitted: bool
    progress: ProgressOut
    questions: List[CandidateQuestionOut]


class AnswerUpdatedOut(BaseModel):
    question_id: str
    draft: QuestionDraftOut


@router.get(
    "/{session_id}/questions",
    response_model=QuestionsSetOut,
    summary="Read the pinned question set with drafts and server time",
)
def get_session_questions(
    session_id: str,
    context: AuthContext = Depends(current_principal),
    connection: sqlite3.Connection = Depends(get_connection),
):
    return service.get_questions(
        connection, session_id, context.principal.id
    )


@router.put(
    "/{session_id}/questions/{question_id}",
    response_model=AnswerUpdatedOut,
    summary="Save one answer draft against its optimistic revision",
)
def update_session_question_answer(
    session_id: str,
    question_id: str,
    body: AnswerIn,
    context: AuthContext = Depends(current_principal),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
):
    return service.update_answer(
        connection,
        session_id,
        question_id,
        context.principal.id,
        body.revision,
        body.kind,
        body.text,
        body.choice_id,
    )
