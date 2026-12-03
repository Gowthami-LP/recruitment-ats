from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import get_current_user, require_managers, require_staff
from app.models import Applicant, User
from app.schemas.applicant import ApplicantCreate, ApplicantOut, ApplicantUpdate
from app.services import storage
from app.services.access import can_view_applicant

router = APIRouter(prefix="/applicants", tags=["Applicants"])


def _get_applicant(db: Session, applicant_id: int) -> Applicant:
    applicant = db.get(Applicant, applicant_id)
    if not applicant:
        raise HTTPException(status_code=404, detail="Applicant not found")
    return applicant


def _email_taken(db: Session, email: str, exclude_id: int | None = None) -> bool:
    stmt = select(Applicant.id).where(Applicant.email == email)
    if exclude_id:
        stmt = stmt.where(Applicant.id != exclude_id)
    return db.scalar(stmt) is not None


@router.post("", response_model=ApplicantOut, status_code=201)
def create_applicant(
    payload: ApplicantCreate, db: Session = Depends(get_db), _: User = Depends(require_staff)
):
    if _email_taken(db, payload.email):
        raise HTTPException(status_code=409, detail="An applicant with this email already exists")
    applicant = Applicant(**payload.model_dump())
    db.add(applicant)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="An applicant with this email already exists"
        ) from None
    db.refresh(applicant)
    return applicant


@router.get("", response_model=list[ApplicantOut])
def list_applicants(
    q: str | None = Query(None, description="Search name, email, skills or company"),
    skills: str | None = Query(None, description="Comma separated; applicant must have ALL"),
    min_experience: float | None = Query(None, ge=0),
    max_experience: float | None = Query(None, ge=0),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    stmt = select(Applicant)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(
                Applicant.full_name.ilike(like),
                Applicant.email.ilike(like),
                Applicant.skills.ilike(like),
                Applicant.current_company.ilike(like),
            )
        )
    if skills:
        for skill in (s.strip() for s in skills.split(",") if s.strip()):
            stmt = stmt.where(Applicant.skills.ilike(f"%{skill}%"))
    if min_experience is not None:
        stmt = stmt.where(Applicant.experience_years >= min_experience)
    if max_experience is not None:
        stmt = stmt.where(Applicant.experience_years <= max_experience)
    stmt = stmt.order_by(Applicant.id.desc()).offset(skip).limit(limit)
    return db.scalars(stmt).all()


@router.get("/{applicant_id}", response_model=ApplicantOut)
def get_applicant(
    applicant_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    applicant = _get_applicant(db, applicant_id)
    if not can_view_applicant(db, user, applicant_id):
        raise HTTPException(status_code=403, detail="You do not have access to this applicant")
    return applicant


@router.put("/{applicant_id}", response_model=ApplicantOut)
def replace_applicant(
    applicant_id: int,
    payload: ApplicantCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    applicant = _get_applicant(db, applicant_id)
    if _email_taken(db, payload.email, exclude_id=applicant_id):
        raise HTTPException(status_code=409, detail="Email already used by another applicant")
    for field, value in payload.model_dump().items():
        setattr(applicant, field, value)
    db.commit()
    db.refresh(applicant)
    return applicant


@router.patch("/{applicant_id}", response_model=ApplicantOut)
def update_applicant(
    applicant_id: int,
    payload: ApplicantUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    applicant = _get_applicant(db, applicant_id)
    data = payload.model_dump(exclude_unset=True, exclude_none=True)
    if "email" in data and _email_taken(db, data["email"], exclude_id=applicant_id):
        raise HTTPException(status_code=409, detail="Email already used by another applicant")
    for field, value in data.items():
        setattr(applicant, field, value)
    db.commit()
    db.refresh(applicant)
    return applicant


@router.delete("/{applicant_id}", status_code=204)
def delete_applicant(
    applicant_id: int, db: Session = Depends(get_db), _: User = Depends(require_managers)
):
    """Deletes the applicant with their applications, interviews and resume files."""
    applicant = _get_applicant(db, applicant_id)
    stored_files = [r.stored_filename for r in applicant.resumes]
    db.delete(applicant)
    db.commit()
    for name in stored_files:
        storage.delete_file(name)
