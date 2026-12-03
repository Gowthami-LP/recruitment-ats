from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import get_current_user, require_staff
from app.models import Applicant, Application, Job, User
from app.models.enums import ApplicationStatus, JobStatus
from app.schemas.application import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationStatusUpdate,
    StageHistoryOut,
    WithdrawRequest,
)
from app.services import pipeline
from app.services.access import can_view_application

router = APIRouter(prefix="/applications", tags=["Applications & Pipeline"])


def _get_application(db: Session, application_id: int) -> Application:
    application = db.get(Application, application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    return application


def _duplicate_error() -> HTTPException:
    return HTTPException(status_code=409, detail="Applicant has already applied for this job")


@router.post("", response_model=ApplicationOut, status_code=201)
def apply_for_job(
    payload: ApplicationCreate, db: Session = Depends(get_db), user: User = Depends(require_staff)
):
    if not db.get(Applicant, payload.applicant_id):
        raise HTTPException(status_code=404, detail="Applicant not found")
    job = db.get(Job, payload.job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != JobStatus.OPEN:
        raise HTTPException(status_code=409, detail="Job is not open for applications")

    # Business rule: one application per applicant per job
    exists = db.scalar(
        select(Application.id).where(
            Application.applicant_id == payload.applicant_id, Application.job_id == payload.job_id
        )
    )
    if exists:
        raise _duplicate_error()

    application = Application(**payload.model_dump(), status=ApplicationStatus.APPLIED)
    db.add(application)
    try:
        db.flush()
        pipeline.record_initial_stage(db, application, user)
        db.commit()
    except IntegrityError:  # unique constraint also protects against race conditions
        db.rollback()
        raise _duplicate_error() from None
    db.refresh(application)
    return application


@router.get("", response_model=list[ApplicationOut])
def list_applications(
    job_id: int | None = None,
    applicant_id: int | None = None,
    app_status: ApplicationStatus | None = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    stmt = select(Application)
    if job_id:
        stmt = stmt.where(Application.job_id == job_id)
    if applicant_id:
        stmt = stmt.where(Application.applicant_id == applicant_id)
    if app_status:
        stmt = stmt.where(Application.status == app_status)
    stmt = stmt.order_by(Application.id.desc()).offset(skip).limit(limit)
    return db.scalars(stmt).all()


@router.get("/by-job/{job_id}", response_model=list[ApplicationOut])
def applications_by_job(
    job_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)
):
    if not db.get(Job, job_id):
        raise HTTPException(status_code=404, detail="Job not found")
    return db.scalars(select(Application).where(Application.job_id == job_id)).all()


@router.get("/by-applicant/{applicant_id}", response_model=list[ApplicationOut])
def applications_by_applicant(
    applicant_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)
):
    if not db.get(Applicant, applicant_id):
        raise HTTPException(status_code=404, detail="Applicant not found")
    return db.scalars(select(Application).where(Application.applicant_id == applicant_id)).all()


@router.get("/{application_id}", response_model=ApplicationOut)
def get_application(
    application_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    application = _get_application(db, application_id)
    if not can_view_application(db, user, application_id):
        raise HTTPException(status_code=403, detail="You do not have access to this application")
    return application


@router.get("/{application_id}/history", response_model=list[StageHistoryOut])
def application_history(
    application_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)
):
    return _get_application(db, application_id).stage_history


@router.patch("/{application_id}/status", response_model=ApplicationOut)
def update_status(
    application_id: int,
    payload: ApplicationStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    application = _get_application(db, application_id)
    pipeline.change_status(db, application, payload.status, user, payload.reason)
    db.commit()
    db.refresh(application)
    return application


@router.post("/{application_id}/withdraw", response_model=ApplicationOut)
def withdraw_application(
    application_id: int,
    payload: WithdrawRequest | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    application = _get_application(db, application_id)
    reason = payload.reason if payload and payload.reason else "Application withdrawn"
    pipeline.change_status(db, application, ApplicationStatus.WITHDRAWN, user, reason)
    db.commit()
    db.refresh(application)
    return application
