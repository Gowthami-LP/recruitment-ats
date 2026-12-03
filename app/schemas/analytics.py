from pydantic import BaseModel


class DashboardOut(BaseModel):
    total_jobs: int
    open_jobs: int
    total_applicants: int
    total_applications: int
    total_interviews: int


class JobApplicantCount(BaseModel):
    job_id: int
    title: str
    applications: int


class ConversionOut(BaseModel):
    total_applications: int
    offered: int
    hired: int
    hiring_conversion_rate_percent: float


class InterviewSuccessOut(BaseModel):
    interviews_with_feedback: int
    recommended_for_selection: int
    success_rate_percent: float


class MonthlyStat(BaseModel):
    month: str  # YYYY-MM
    applications: int
    interviews: int
    hires: int
