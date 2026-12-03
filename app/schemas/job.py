from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import EmploymentType, JobStatus


class JobBase(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=1)
    department: str = Field(min_length=1, max_length=100)
    location: str = Field(min_length=1, max_length=100)
    experience_min: int = Field(0, ge=0, le=60)
    experience_max: int = Field(ge=0, le=60)
    salary_min: int = Field(0, ge=0)
    salary_max: int = Field(ge=0)
    employment_type: EmploymentType = EmploymentType.FULL_TIME
    status: JobStatus = JobStatus.OPEN

    @model_validator(mode="after")
    def check_ranges(self):
        if self.experience_max < self.experience_min:
            raise ValueError("experience_max must be >= experience_min")
        if self.salary_max < self.salary_min:
            raise ValueError("salary_max must be >= salary_min")
        return self


class JobCreate(JobBase):
    pass


class JobUpdate(BaseModel):
    """All fields optional - used for PATCH."""

    title: str | None = Field(None, min_length=2, max_length=200)
    description: str | None = Field(None, min_length=1)
    department: str | None = Field(None, min_length=1, max_length=100)
    location: str | None = Field(None, min_length=1, max_length=100)
    experience_min: int | None = Field(None, ge=0, le=60)
    experience_max: int | None = Field(None, ge=0, le=60)
    salary_min: int | None = Field(None, ge=0)
    salary_max: int | None = Field(None, ge=0)
    employment_type: EmploymentType | None = None
    status: JobStatus | None = None


class JobOut(JobBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_by: int | None
    created_at: datetime
    updated_at: datetime
