"""Recruitment pipeline rules + stage history."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Application, ApplicationStageHistory, User
from app.models.enums import ApplicationStatus as S
from app.models.enums import InterviewStatus

ALLOWED_TRANSITIONS: dict[S, set[S]] = {
    S.APPLIED: {S.SCREENING, S.REJECTED, S.WITHDRAWN},
    S.SCREENING: {S.SHORTLISTED, S.REJECTED, S.WITHDRAWN},
    S.SHORTLISTED: {S.INTERVIEW, S.REJECTED, S.WITHDRAWN},
    S.INTERVIEW: {S.SELECTED, S.REJECTED, S.WITHDRAWN},
    S.SELECTED: {S.OFFERED, S.REJECTED, S.WITHDRAWN},
    S.OFFERED: {S.HIRED, S.REJECTED, S.WITHDRAWN},
    S.HIRED: set(),
    S.REJECTED: set(),
    S.WITHDRAWN: set(),
}


def record_initial_stage(db: Session, application: Application, user: User) -> None:
    db.add(
        ApplicationStageHistory(
            application_id=application.id,
            from_status=None,
            to_status=application.status,
            changed_by=user.id,
            reason="Application submitted",
        )
    )


def change_status(
    db: Session,
    application: Application,
    new_status: S,
    user: User,
    reason: str | None = None,
) -> None:
    """Validate and apply a stage change, writing a history row. Caller commits."""
    current = application.status
    if new_status == current:
        raise HTTPException(status_code=409, detail=f"Application is already {current.value}")
    if new_status not in ALLOWED_TRANSITIONS[current]:
        allowed = ", ".join(s.value for s in ALLOWED_TRANSITIONS[current]) or "none (final stage)"
        raise HTTPException(
            status_code=409,
            detail=f"Cannot move from {current.value} to {new_status.value}. Allowed: {allowed}",
        )

    application.status = new_status
    db.add(
        ApplicationStageHistory(
            application_id=application.id,
            from_status=current,
            to_status=new_status,
            changed_by=user.id,
            reason=reason,
        )
    )

    # A rejected/withdrawn candidate should not keep upcoming interviews.
    if new_status in (S.REJECTED, S.WITHDRAWN):
        for interview in application.interviews:
            if interview.status == InterviewStatus.SCHEDULED:
                interview.status = InterviewStatus.CANCELLED
