"""Request and response contracts for assessment authoring (CAST-54).

Strict models with ``extra="forbid"`` match the repository convention from
CAST-24. Draft writes always carry the current ``revision`` so stale edits
are rejected with 409 before they can overwrite newer authoring work.
"""

from __future__ import annotations

from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

QuestionType = Literal[
    "short_text",
    "long_text",
    "numeric",
    "multiple_choice",
    "rubric",
]
DraftStatus = Literal["draft"]

Title = Annotated[str, Field(min_length=1, max_length=120)]
Prompt = Annotated[str, Field(min_length=1, max_length=4000)]
Label = Annotated[str, Field(min_length=1, max_length=120)]
Description = Annotated[str, Field(max_length=4000)]
Points = Annotated[int, Field(ge=0, le=1000)]
Duration = Annotated[int, Field(ge=1, le=480)]
Revision = Annotated[int, Field(ge=1)]
IsoTimestamp = Annotated[str, Field(min_length=10, max_length=40)]


class AuthoringModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RubricLevelIn(AuthoringModel):
    max_points: Points
    # ``None`` marks an explicitly unfilled level; the UI keeps it visible.
    description: Optional[Annotated[str, Field(min_length=1, max_length=2000)]]


class RubricCriterionIn(AuthoringModel):
    label: Label
    description: Description = ""
    levels: List[RubricLevelIn] = Field(min_length=1, max_length=10)


class QuestionIn(AuthoringModel):
    question_type: QuestionType
    prompt: Prompt
    points_max: Points = 0
    requirements: Description = ""
    ai_policy_enabled: bool = False
    rubric: List[RubricCriterionIn] = Field(default_factory=list, max_length=10)


class QuestionUpdateIn(AuthoringModel):
    question_type: Optional[QuestionType] = None
    prompt: Optional[Prompt] = None
    points_max: Optional[Points] = None
    requirements: Optional[Description] = None
    ai_policy_enabled: Optional[bool] = None
    rubric: Optional[List[RubricCriterionIn]] = Field(
        default=None, max_length=10
    )


class QuestionOrderIn(AuthoringModel):
    question_ids: List[Annotated[str, Field(min_length=1, max_length=64)]] = Field(
        min_length=1, max_length=100
    )


class DraftCreateIn(AuthoringModel):
    title: Title
    description: Description = ""
    duration_minutes: Duration
    scheduled_at: Optional[IsoTimestamp] = None
    score_threshold: Annotated[int, Field(ge=0, le=100000)] = 0


class DraftUpdateIn(DraftCreateIn):
    revision: Revision


class RubricLevelOut(AuthoringModel):
    id: str
    max_points: int
    description: Optional[str]
    position: int


class RubricCriterionOut(AuthoringModel):
    id: str
    label: str
    description: str
    position: int
    levels: List[RubricLevelOut]


class QuestionOut(AuthoringModel):
    id: str
    question_type: QuestionType
    prompt: str
    position: int
    points_max: int
    requirements: str
    ai_policy_enabled: bool
    rubric: List[RubricCriterionOut]


class DraftOut(AuthoringModel):
    id: str
    organization_id: str
    title: str
    description: str
    duration_minutes: int
    scheduled_at: Optional[str]
    score_threshold: int
    revision: int
    status: DraftStatus
    created_at: str
    updated_at: str


class DraftDetailOut(DraftOut):
    questions: List[QuestionOut]
    total_points: int


class SnapshotOut(AuthoringModel):
    draft_id: str
    revision: int
    title: str
    description: str
    duration_minutes: int
    scheduled_at: Optional[str]
    score_threshold: int
    total_points: int
    questions: List[QuestionOut]


class IdOut(AuthoringModel):
    id: str


ReleaseStatus = Literal["scheduled", "published", "ended"]


class PublishIn(AuthoringModel):
    """Publish request; ``revision`` must match the draft's current revision."""

    revision: Revision


class ReleaseOut(AuthoringModel):
    id: str
    organization_id: str
    draft_id: str
    title: str
    status: ReleaseStatus
    current_version: int
    scheduled_at: Optional[str]
    ended_at: Optional[str]
    created_at: str
    updated_at: str


class ReleasePageOut(AuthoringModel):
    items: List[ReleaseOut]
    limit: int
    next_cursor: Optional[str]


class ReleaseDetailOut(ReleaseOut):
    snapshot: SnapshotOut
