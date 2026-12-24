"""Assessment attempt domain root (CAST-26).

Mounts the candidate question endpoints under the assessment session
prefix. Attempt handoff, timing-policy enforcement, and submission land
with CAST-55.
"""

from fastapi import APIRouter

from backend.app.domains.assessment.questions.router import (
    router as questions_router,
)

router = APIRouter(prefix="/sessions", tags=["assessment"])
router.include_router(questions_router)
