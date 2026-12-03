from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import get_current_user, require_staff
from app.models import Applicant, Resume, User
from app.schemas.resume import ResumeOut
from app.services import storage
from app.services.access import can_view_applicant

router = APIRouter(tags=["Resumes"])


def _get_resume(db: Session, resume_id: int) -> Resume:
    resume = db.get(Resume, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    return resume


@router.post("/applicants/{applicant_id}/resumes", response_model=ResumeOut, status_code=201)
def upload_resume(
    applicant_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    if not db.get(Applicant, applicant_id):
        raise HTTPException(status_code=404, detail="Applicant not found")
    original, stored, content_type, size = storage.save_upload(file)
    resume = Resume(
        applicant_id=applicant_id,
        original_filename=original,
        stored_filename=stored,
        content_type=content_type,
        file_size=size,
    )
    db.add(resume)
    try:
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_file(stored)
        raise
    db.refresh(resume)
    return resume


@router.get("/applicants/{applicant_id}/resumes", response_model=list[ResumeOut])
def list_resumes(
    applicant_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    if not db.get(Applicant, applicant_id):
        raise HTTPException(status_code=404, detail="Applicant not found")
    if not can_view_applicant(db, user, applicant_id):
        raise HTTPException(status_code=403, detail="You do not have access to this applicant")
    return db.scalars(select(Resume).where(Resume.applicant_id == applicant_id)).all()


@router.get("/resumes/{resume_id}/download")
def download_resume(
    resume_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    resume = _get_resume(db, resume_id)
    if not can_view_applicant(db, user, resume.applicant_id):
        raise HTTPException(status_code=403, detail="You do not have access to this resume")
    path = storage.file_path(resume.stored_filename)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Resume file is missing on the server")
    return FileResponse(path, media_type=resume.content_type, filename=resume.original_filename)


@router.put("/resumes/{resume_id}", response_model=ResumeOut)
def replace_resume(
    resume_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    resume = _get_resume(db, resume_id)
    old_stored = resume.stored_filename
    original, stored, content_type, size = storage.save_upload(file)
    resume.original_filename = original
    resume.stored_filename = stored
    resume.content_type = content_type
    resume.file_size = size
    try:
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_file(stored)
        raise
    storage.delete_file(old_stored)
    db.refresh(resume)
    return resume


@router.delete("/resumes/{resume_id}", status_code=204)
def delete_resume(
    resume_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)
):
    resume = _get_resume(db, resume_id)
    stored = resume.stored_filename
    db.delete(resume)
    db.commit()
    storage.delete_file(stored)
