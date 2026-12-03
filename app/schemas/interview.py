from datetime import UTC, datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from app.models.enums import InterviewStatus, InterviewType, Recommendation


class InterviewCreate(BaseModel):
    application_id: int
    interviewer_id: int
    scheduled_at: AwareDatetime
    interview_type: InterviewType = InterviewType.TECHNICAL
    meeting_link: str | None = Field(None, max_length=500)

    @field_validator("scheduled_at")
    @classmethod
    def must_be_future(cls, v: datetime) -> datetime:
        if v <= datetime.now(UTC):
            raise ValueError("scheduled_at must be in the future")
        return v


class InterviewStatusUpdate(BaseModel):
    status: InterviewStatus


class FeedbackCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    comments: str = Field(min_length=1, max_length=5000)
    recommendation: Recommendation


class FeedbackOut(FeedbackCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    interview_id: int
    submitted_at: datetime


class InterviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    interviewer_id: int
    scheduled_at: datetime
    interview_type: InterviewType
    status: InterviewStatus
    meeting_link: str | None
    created_at: datetime
    feedback: FeedbackOut | None = None
