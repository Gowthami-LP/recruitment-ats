from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ApplicationStatus


class ApplicationCreate(BaseModel):
    applicant_id: int
    job_id: int
    cover_letter: str | None = Field(None, max_length=5000)


class ApplicationStatusUpdate(BaseModel):
    status: ApplicationStatus
    reason: str | None = Field(None, max_length=1000)


class WithdrawRequest(BaseModel):
    reason: str | None = Field(None, max_length=1000)


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    applicant_id: int
    job_id: int
    cover_letter: str | None
    status: ApplicationStatus
    applied_at: datetime
    updated_at: datetime


class StageHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    from_status: ApplicationStatus | None
    to_status: ApplicationStatus
    changed_by: int | None
    reason: str | None
    changed_at: datetime
