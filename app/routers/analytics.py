from fastapi import APIRouter, Depends, Query
from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import require_managers
from app.models import (
    Applicant,
    Application,
    ApplicationStageHistory,
    Interview,
    InterviewFeedback,
    Job,
    User,
)
from app.models.enums import ApplicationStatus, JobStatus, Recommendation
from app.schemas.analytics import (
    ConversionOut,
    DashboardOut,
    InterviewSuccessOut,
    JobApplicantCount,
    MonthlyStat,
)

router = APIRouter(prefix="/analytics", tags=["Analytics & Reporting"])


def _count(db: Session, stmt) -> int:
    return db.scalar(stmt) or 0


def _percent(part: int, whole: int) -> float:
    return round(part / whole * 100, 2) if whole else 0.0


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db), _: User = Depends(require_managers)):
    return DashboardOut(
        total_jobs=_count(db, select(func.count(Job.id))),
        open_jobs=_count(db, select(func.count(Job.id)).where(Job.status == JobStatus.OPEN)),
        total_applicants=_count(db, select(func.count(Applicant.id))),
        total_applications=_count(db, select(func.count(Application.id))),
        total_interviews=_count(db, select(func.count(Interview.id))),
    )


@router.get("/applications-by-stage", response_model=dict[str, int])
def applications_by_stage(db: Session = Depends(get_db), _: User = Depends(require_managers)):
    result = {s.value: 0 for s in ApplicationStatus}
    rows = db.execute(select(Application.status, func.count(Application.id)).group_by(Application.status))
    for stage, total in rows:
        result[stage.value] = total
    return result


@router.get("/applicants-per-job", response_model=list[JobApplicantCount])
def applicants_per_job(db: Session = Depends(get_db), _: User = Depends(require_managers)):
    total = func.count(Application.id)
    rows = db.execute(
        select(Job.id, Job.title, total)
        .outerjoin(Application, Application.job_id == Job.id)
        .group_by(Job.id, Job.title)
        .order_by(total.desc(), Job.id)
    )
    return [JobApplicantCount(job_id=i, title=t, applications=n) for i, t, n in rows]


@router.get("/hiring-conversion", response_model=ConversionOut)
def hiring_conversion(db: Session = Depends(get_db), _: User = Depends(require_managers)):
    total = _count(db, select(func.count(Application.id)))
    hired = _count(
        db, select(func.count(Application.id)).where(Application.status == ApplicationStatus.HIRED)
    )
    offered = _count(
        db,
        select(func.count(Application.id)).where(
            Application.status.in_([ApplicationStatus.OFFERED, ApplicationStatus.HIRED])
        ),
    )
    return ConversionOut(
        total_applications=total,
        offered=offered,
        hired=hired,
        hiring_conversion_rate_percent=_percent(hired, total),
    )


@router.get("/interview-success-rate", response_model=InterviewSuccessOut)
def interview_success_rate(db: Session = Depends(get_db), _: User = Depends(require_managers)):
    total = _count(db, select(func.count(InterviewFeedback.id)))
    positive = _count(
        db,
        select(func.count(InterviewFeedback.id)).where(
            InterviewFeedback.recommendation == Recommendation.SELECTED
        ),
    )
    return InterviewSuccessOut(
        interviews_with_feedback=total,
        recommended_for_selection=positive,
        success_rate_percent=_percent(positive, total),
    )


@router.get("/monthly", response_model=list[MonthlyStat])
def monthly_statistics(
    year: int | None = Query(None, ge=2000, le=2100),
    db: Session = Depends(get_db),
    _: User = Depends(require_managers),
):
    stats: dict[tuple[int, int], dict[str, int]] = {}

    def collect(column, key: str, *conditions) -> None:
        y, m = extract("year", column), extract("month", column)
        stmt = select(y, m, func.count()).where(*conditions).group_by(y, m)
        if year:
            stmt = stmt.where(y == year)
        for yy, mm, total in db.execute(stmt):
            bucket = stats.setdefault((int(yy), int(mm)), {"applications": 0, "interviews": 0, "hires": 0})
            bucket[key] = int(total)

    collect(Application.applied_at, "applications")
    collect(Interview.scheduled_at, "interviews")
    collect(
        ApplicationStageHistory.changed_at,
        "hires",
        ApplicationStageHistory.to_status == ApplicationStatus.HIRED,
    )
    return [
        MonthlyStat(month=f"{y:04d}-{m:02d}", **values) for (y, m), values in sorted(stats.items())
    ]
