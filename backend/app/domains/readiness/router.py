"""Candidate readiness endpoints (CAST-25).

Candidate-facing probes and mutations for one invitation: status, consent,
device check result, non-scored practice, and the authorize-only Start
action. Authentication is required; membership is not (the candidate need
not belong to the workspace). Mutating routes pass the shared-origin CSRF
check. The response never carries another account's data.
"""

from __future__ import annotations

import sqlite3
from typing import Optional, Union

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.auth import AuthContext
from backend.app.core.deps import (
    current_principal,
    get_connection,
    require_same_origin,
)
from backend.app.domains.readiness import service

router = APIRouter(prefix="/readiness", tags=["readiness"])


class ReadinessModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ConsentIn(ReadinessModel):
    revision: int = Field(ge=1, le=1000)


class DeviceCheckIn(ReadinessModel):
    passed: bool


class ConsentStateOut(ReadinessModel):
    state: str
    revision: int
    consented_at: Optional[str]


class DeviceCheckOut(ReadinessModel):
    state: str
    checked_at: Optional[str]


class PracticeOut(ReadinessModel):
    state: str
    completed_at: Optional[str]


class ReadinessReadyOut(ReadinessModel):
    outcome: str
    invitation_id: str
    assessment_id: str
    release_version: int
    title: str
    duration_minutes: Optional[int]
    question_count: int
    expires_at: Optional[str]
    consent: ConsentStateOut
    device_check: DeviceCheckOut
    practice: PracticeOut
    start_authorized: bool
    start_authorized_at: Optional[str]


class ReadinessClosedOut(ReadinessModel):
    outcome: str
    closed_at: Optional[str]


class StartAuthorizationOut(ReadinessReadyOut):
    handoff: str


ReadinessStatusOut = Union[ReadinessReadyOut, ReadinessClosedOut]


@router.get(
    "/{invitation_id}/status",
    response_model=ReadinessStatusOut,
    summary="Probe readiness: ready summary, closed card, or one safe 410",
)
def get_readiness_status(
    invitation_id: str,
    context: AuthContext = Depends(current_principal),
    connection: sqlite3.Connection = Depends(get_connection),
):
    return service.get_readiness_status(
        connection, invitation_id, context.principal.id
    )


@router.post(
    "/{invitation_id}/consent",
    response_model=ReadinessReadyOut,
    summary="Persist consent against a revision; repeating it is a no-op",
)
def record_consent(
    invitation_id: str,
    body: ConsentIn,
    context: AuthContext = Depends(current_principal),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
):
    return service.record_consent(
        connection, invitation_id, context.principal.id, body.revision
    )


@router.post(
    "/{invitation_id}/device-check",
    response_model=ReadinessReadyOut,
    summary="Record the latest device/environment check result",
)
def record_device_check(
    invitation_id: str,
    body: DeviceCheckIn,
    context: AuthContext = Depends(current_principal),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
):
    return service.record_device_check(
        connection, invitation_id, context.principal.id, body.passed
    )


@router.post(
    "/{invitation_id}/practice",
    response_model=ReadinessReadyOut,
    summary="Complete the non-scored practice sample",
)
def complete_practice(
    invitation_id: str,
    context: AuthContext = Depends(current_principal),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
):
    return service.complete_practice(
        connection, invitation_id, context.principal.id
    )


@router.post(
    "/{invitation_id}/start-authorization",
    response_model=StartAuthorizationOut,
    summary="Authorize the Start action without starting an attempt",
)
def authorize_start(
    invitation_id: str,
    context: AuthContext = Depends(current_principal),
    connection: sqlite3.Connection = Depends(get_connection),
    _origin: None = Depends(require_same_origin),
):
    return service.authorize_start(
        connection, invitation_id, context.principal.id
    )
