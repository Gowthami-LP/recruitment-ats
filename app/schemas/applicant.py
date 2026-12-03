from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

PHONE_PATTERN = r"^\+?[0-9]{7,15}$"


class ApplicantBase(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(pattern=PHONE_PATTERN)
    skills: str = Field("", max_length=2000, description="Comma separated, e.g. 'Python, FastAPI'")
    experience_years: float = Field(0, ge=0, le=60)
    current_company: str | None = Field(None, max_length=150)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.lower()


class ApplicantCreate(ApplicantBase):
    pass


class ApplicantUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=120)
    email: EmailStr | None = None
    phone: str | None = Field(None, pattern=PHONE_PATTERN)
    skills: str | None = Field(None, max_length=2000)
    experience_years: float | None = Field(None, ge=0, le=60)
    current_company: str | None = Field(None, max_length=150)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str | None) -> str | None:
        return v.lower() if v else v


class ApplicantOut(ApplicantBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
