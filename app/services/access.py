"""Row-level access checks (an interviewer may only see candidates they interview)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.deps import STAFF_ROLES
from app.models import Application, Interview, User


def can_view_applicant(db: Session, user: User, applicant_id: int) -> bool:
    if user.role in STAFF_ROLES:
        return True
    stmt = (
        select(Interview.id)
        .join(Application, Application.id == Interview.application_id)
        .where(Application.applicant_id == applicant_id, Interview.interviewer_id == user.id)
        .limit(1)
    )
    return db.scalar(stmt) is not None


def can_view_application(db: Session, user: User, application_id: int) -> bool:
    if user.role in STAFF_ROLES:
        return True
    stmt = (
        select(Interview.id)
        .where(Interview.application_id == application_id, Interview.interviewer_id == user.id)
        .limit(1)
    )
    return db.scalar(stmt) is not None
