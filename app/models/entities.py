import enum
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import (
    ApplicationStatus,
    EmploymentType,
    InterviewStatus,
    InterviewType,
    JobStatus,
    Recommendation,
    UserRole,
)


def enum_col(enum_cls: type[enum.Enum]) -> SAEnum:
    """Store enums as VARCHAR for consistent database representation."""
    return SAEnum(enum_cls, native_enum=False, length=30, create_constraint=False)


def _now_col() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(enum_col(UserRole), default=UserRole.RECRUITER)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = _now_col()

    jobs: Mapped[list["Job"]] = relationship(back_populates="creator")


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("experience_max >= experience_min", name="experience_range"),
        CheckConstraint("salary_max >= salary_min", name="salary_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str] = mapped_column(Text)
    department: Mapped[str] = mapped_column(String(100), index=True)
    location: Mapped[str] = mapped_column(String(100), index=True)
    experience_min: Mapped[int] = mapped_column(Integer, default=0)
    experience_max: Mapped[int] = mapped_column(Integer)
    salary_min: Mapped[int] = mapped_column(Integer, default=0)
    salary_max: Mapped[int] = mapped_column(Integer)
    employment_type: Mapped[EmploymentType] = mapped_column(
        enum_col(EmploymentType), default=EmploymentType.FULL_TIME
    )
    status: Mapped[JobStatus] = mapped_column(enum_col(JobStatus), default=JobStatus.OPEN, index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = _now_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    creator: Mapped[User | None] = relationship(back_populates="jobs")
    applications: Mapped[list["Application"]] = relationship(back_populates="job")


class Applicant(Base):
    __tablename__ = "applicants"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(20))
    skills: Mapped[str] = mapped_column(Text, default="")
    experience_years: Mapped[float] = mapped_column(default=0)
    current_company: Mapped[str | None] = mapped_column(String(150))
    created_at: Mapped[datetime] = _now_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    applications: Mapped[list["Application"]] = relationship(
        back_populates="applicant", cascade="all, delete-orphan"
    )
    resumes: Mapped[list["Resume"]] = relationship(
        back_populates="applicant", cascade="all, delete-orphan"
    )


class Application(Base):
    """Association table between applicants and jobs (many-to-many)."""

    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("applicant_id", "job_id", name="uq_applications_applicant_job"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    applicant_id: Mapped[int] = mapped_column(
        ForeignKey("applicants.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="RESTRICT"), index=True)
    cover_letter: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ApplicationStatus] = mapped_column(
        enum_col(ApplicationStatus), default=ApplicationStatus.APPLIED, index=True
    )
    applied_at: Mapped[datetime] = _now_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    applicant: Mapped[Applicant] = relationship(back_populates="applications")
    job: Mapped[Job] = relationship(back_populates="applications")
    stage_history: Mapped[list["ApplicationStageHistory"]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="ApplicationStageHistory.id",
    )
    interviews: Mapped[list["Interview"]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )


class ApplicationStageHistory(Base):
    __tablename__ = "application_stage_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    from_status: Mapped[ApplicationStatus | None] = mapped_column(enum_col(ApplicationStatus))
    to_status: Mapped[ApplicationStatus] = mapped_column(enum_col(ApplicationStatus))
    changed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reason: Mapped[str | None] = mapped_column(Text)
    changed_at: Mapped[datetime] = _now_col()

    application: Mapped[Application] = relationship(back_populates="stage_history")


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(primary_key=True)
    applicant_id: Mapped[int] = mapped_column(
        ForeignKey("applicants.id", ondelete="CASCADE"), index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_filename: Mapped[str] = mapped_column(String(100), unique=True)
    content_type: Mapped[str] = mapped_column(String(150))
    file_size: Mapped[int] = mapped_column(Integer)
    uploaded_at: Mapped[datetime] = _now_col()

    applicant: Mapped[Applicant] = relationship(back_populates="resumes")


class Interview(Base):
    __tablename__ = "interviews"
    __table_args__ = (Index("ix_interviews_scheduled_at", "scheduled_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    interviewer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    interview_type: Mapped[InterviewType] = mapped_column(
        enum_col(InterviewType), default=InterviewType.TECHNICAL
    )
    status: Mapped[InterviewStatus] = mapped_column(
        enum_col(InterviewStatus), default=InterviewStatus.SCHEDULED
    )
    meeting_link: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = _now_col()

    application: Mapped[Application] = relationship(back_populates="interviews")
    interviewer: Mapped[User] = relationship()
    feedback: Mapped["InterviewFeedback | None"] = relationship(
        back_populates="interview", cascade="all, delete-orphan", uselist=False
    )


class InterviewFeedback(Base):
    __tablename__ = "interview_feedback"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    interview_id: Mapped[int] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), unique=True
    )
    rating: Mapped[int] = mapped_column(Integer)
    comments: Mapped[str] = mapped_column(Text)
    recommendation: Mapped[Recommendation] = mapped_column(enum_col(Recommendation))
    submitted_at: Mapped[datetime] = _now_col()

    interview: Mapped[Interview] = relationship(back_populates="feedback")
