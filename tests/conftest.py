import os
import tempfile

# Must be set BEFORE the app is imported
os.environ["SECRET_KEY"] = "test-secret-key-not-for-production"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="ats-uploads-")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _login(client, email, password="StrongPass123"):
    r = client.post("/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def admin(client):
    """First registered user is bootstrapped as ADMIN."""
    r = client.post(
        "/auth/register",
        json={"full_name": "Admin User", "email": "admin@abctech.com", "password": "StrongPass123"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["role"] == "ADMIN"
    return _login(client, "admin@abctech.com")


@pytest.fixture()
def make_user(client, admin):
    def _make(email, role):
        r = client.post(
            "/auth/register",
            headers=admin,
            json={"full_name": "Some User", "email": email, "password": "StrongPass123", "role": role},
        )
        assert r.status_code == 201, r.text
        return r.json()["id"], _login(client, email)

    return _make


JOB = {
    "title": "Python Backend Developer",
    "description": "Develop backend APIs using FastAPI.",
    "department": "Engineering",
    "location": "Bengaluru",
    "experience_min": 2,
    "experience_max": 4,
    "salary_min": 600000,
    "salary_max": 1000000,
    "employment_type": "FULL_TIME",
    "status": "OPEN",
}
APPLICANT = {
    "full_name": "Priya Reddy",
    "email": "priya@gmail.com",
    "phone": "9876543210",
    "skills": "Python, FastAPI, PostgreSQL, Docker",
    "experience_years": 3,
    "current_company": "XYZ Technologies",
}


@pytest.fixture()
def job(client, admin):
    r = client.post("/jobs", json=JOB, headers=admin)
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture()
def applicant(client, admin):
    r = client.post("/applicants", json=APPLICANT, headers=admin)
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture()
def application(client, admin, job, applicant):
    r = client.post(
        "/applications",
        json={"applicant_id": applicant["id"], "job_id": job["id"], "cover_letter": "Hello"},
        headers=admin,
    )
    assert r.status_code == 201, r.text
    return r.json()
