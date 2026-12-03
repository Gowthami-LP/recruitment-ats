from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import get_current_user, require_staff
from app.models import Application, Interview, InterviewFeedback, User
from app.models.enums import ApplicationStatus, InterviewStatus, UserRole
from app.schemas.interview import (
    FeedbackCreate,
    FeedbackOut,
    InterviewCreate,
    InterviewOut,
    InterviewStatusUpdate,
)
from app.services import pipeline

router = APIRouter(prefix="/interviews", tags=["Interviews"])

SCHEDULABLE_STAGES = (ApplicationStatus.SHORTLISTED, ApplicationStatus.INTERVIEW)


def _get_interview(db: Session, interview_id: int) -> Interview:
    interview = db.get(Interview, interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    return interview


def _ensure_can_access(user: User, interview: Interview) -> None:
    if user.role == UserRole.INTERVIEWER and interview.interviewer_id != user.id:
        raise HTTPException(status_code=403, detail="This interview is not assigned to you")


@router.post("", response_model=InterviewOut, status_code=201)
def schedule_interview(
    payload: InterviewCreate, db: Session = Depends(get_db), user: User = Depends(require_staff)
):
    application = db.get(Application, payload.application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    if application.status not in SCHEDULABLE_STAGES:
        raise HTTPException(
            status_code=409,
            detail="Interviews can only be scheduled for SHORTLISTED or INTERVIEW applications",
        )
    interviewer = db.get(User, payload.interviewer_id)
    if not interviewer or not interviewer.is_active:
        raise HTTPException(status_code=404, detail="Interviewer not found")

    interview = Interview(**payload.model_dump())
    db.add(interview)
    if application.status == ApplicationStatus.SHORTLISTED:
        pipeline.change_status(
            db, application, ApplicationStatus.INTERVIEW, user, "Interview scheduled"
        )
    db.commit()
    db.refresh(interview)
    return interview


@router.get("", response_model=list[InterviewOut])
def list_interviews(
    application_id: int | None = None,
    interviewer_id: int | None = None,
    interview_status: InterviewStatus | None = Query(None, alias="status"),
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(Interview)
    if user.role == UserRole.INTERVIEWER:
        stmt = stmt.where(Interview.interviewer_id == user.id)  # only their own
    elif interviewer_id:
        stmt = stmt.where(Interview.interviewer_id == interviewer_id)
    if application_id:
        stmt = stmt.where(Interview.application_id == application_id)
    if interview_status:
        stmt = stmt.where(Interview.status == interview_status)
    if from_date:
        stmt = stmt.where(Interview.scheduled_at >= from_date)
    if to_date:
        stmt = stmt.where(Interview.scheduled_at <= to_date)
    stmt = stmt.order_by(Interview.scheduled_at).offset(skip).limit(limit)
    return db.scalars(stmt).all()


@router.get("/{interview_id}", response_model=InterviewOut)
def get_interview(
    interview_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    interview = _get_interview(db, interview_id)
    _ensure_can_access(user, interview)
    return interview


@router.patch("/{interview_id}/status", response_model=InterviewOut)
def update_interview_status(
    interview_id: int,
    payload: InterviewStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    interview = _get_interview(db, interview_id)
    _ensure_can_access(user, interview)
    if interview.status != InterviewStatus.SCHEDULED:
        raise HTTPException(
            status_code=409, detail=f"Interview is already {interview.status.value}"
        )
    if payload.status == InterviewStatus.SCHEDULED:
        raise HTTPException(status_code=409, detail="Interview is already SCHEDULED")
    interview.status = payload.status
    db.commit()
    db.refresh(interview)
    return interview


@router.post("/{interview_id}/cancel", response_model=InterviewOut)
def cancel_interview(
    interview_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)
):
    interview = _get_interview(db, interview_id)
    if interview.status != InterviewStatus.SCHEDULED:
        raise HTTPException(
            status_code=409, detail=f"Only SCHEDULED interviews can be cancelled ({interview.status.value})"
        )
    interview.status = InterviewStatus.CANCELLED
    db.commit()
    db.refresh(interview)
    return interview


@router.post("/{interview_id}/feedback", response_model=FeedbackOut, status_code=201)
def submit_feedback(
    interview_id: int,
    payload: FeedbackCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    interview = _get_interview(db, interview_id)
    if user.role != UserRole.ADMIN and interview.interviewer_id != user.id:
        raise HTTPException(
            status_code=403, detail="Only the assigned interviewer can submit feedback"
        )
    if interview.status in (InterviewStatus.CANCELLED, InterviewStatus.NO_SHOW):
        raise HTTPException(
            status_code=409, detail=f"Cannot add feedback to a {interview.status.value} interview"
        )
    if interview.feedback is not None:
        raise HTTPException(status_code=409, detail="Feedback was already submitted")

    feedback = InterviewFeedback(interview_id=interview.id, **payload.model_dump())
    db.add(feedback)
    interview.status = InterviewStatus.COMPLETED
    db.commit()
    db.refresh(feedback)
    return feedback
