from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import get_current_user, require_managers, require_staff
from app.models import Application, Job, User
from app.models.enums import JobStatus
from app.schemas.job import JobCreate, JobOut, JobUpdate

router = APIRouter(prefix="/jobs", tags=["Jobs"])


def _get_job(db: Session, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


def _check_ranges(job: Job) -> None:
    if job.experience_max < job.experience_min:
        raise HTTPException(status_code=422, detail="experience_max must be >= experience_min")
    if job.salary_max < job.salary_min:
        raise HTTPException(status_code=422, detail="salary_max must be >= salary_min")


@router.post("", response_model=JobOut, status_code=201)
def create_job(
    payload: JobCreate, db: Session = Depends(get_db), user: User = Depends(require_staff)
):
    job = Job(**payload.model_dump(), created_by=user.id)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.get("", response_model=list[JobOut])
def list_jobs(
    job_status: JobStatus | None = Query(None, alias="status"),
    department: str | None = None,
    location: str | None = None,
    q: str | None = Query(None, description="Search in title/description"),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(Job)
    if job_status:
        stmt = stmt.where(Job.status == job_status)
    if department:
        stmt = stmt.where(Job.department.ilike(department))
    if location:
        stmt = stmt.where(Job.location.ilike(location))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Job.title.ilike(like), Job.description.ilike(like)))
    stmt = stmt.order_by(Job.id.desc()).offset(skip).limit(limit)
    return db.scalars(stmt).all()


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return _get_job(db, job_id)


@router.put("/{job_id}", response_model=JobOut)
def replace_job(
    job_id: int,
    payload: JobCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    job = _get_job(db, job_id)
    for field, value in payload.model_dump().items():
        setattr(job, field, value)
    db.commit()
    db.refresh(job)
    return job


@router.patch("/{job_id}", response_model=JobOut)
def update_job(
    job_id: int,
    payload: JobUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    job = _get_job(db, job_id)
    for field, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(job, field, value)
    try:
        _check_ranges(job)
    except HTTPException:
        db.rollback()
        raise
    db.commit()
    db.refresh(job)
    return job


@router.delete("/{job_id}", status_code=204)
def delete_job(
    job_id: int, db: Session = Depends(get_db), _: User = Depends(require_managers)
):
    job = _get_job(db, job_id)
    has_applications = db.scalar(select(Application.id).where(Application.job_id == job_id).limit(1))
    if has_applications:
        raise HTTPException(
            status_code=409,
            detail="Job has applications and cannot be deleted. Set its status to CLOSED instead.",
        )
    db.delete(job)
    db.commit()
