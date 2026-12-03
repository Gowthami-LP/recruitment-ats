# Recruitment & Applicant Tracking System (ATS)

FastAPI + PostgreSQL backend for managing job openings, applicants, resumes, interviews,
the hiring pipeline and recruitment analytics.

**Stack:** Python 3.12 · FastAPI · SQLAlchemy 2 · PostgreSQL · Pydantic v2 · JWT (PyJWT) · Bcrypt ·
Pytest · Docker / Compose · GitHub Actions (Ruff, Bandit, pip-audit, Trivy, GHCR)

## Quick start (Docker)

```bash
cp .env.example .env          # then edit POSTGRES_PASSWORD, POSTGRES_PASSWORD_URLENCODED and SECRET_KEY
python -c "import secrets; print(secrets.token_urlsafe(64))"   # paste as SECRET_KEY
docker compose up --build
```

For Docker Compose, set `POSTGRES_PASSWORD_URLENCODED` to the URL-encoded form of
`POSTGRES_PASSWORD` (for example, encode `@` as `%40`).

Open **http://localhost:8000/docs** (Swagger UI). Missing database tables are created automatically on startup.

### First steps in Swagger

1. `POST /auth/register` - the **first** user is automatically made **ADMIN** (no token needed).
2. Click **Authorize** (top right), log in with email + password.
3. As ADMIN, call `POST /auth/register` again to create HR_MANAGER / RECRUITER / INTERVIEWER users.

## Run locally (without Docker for the API)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                      # point DATABASE_URL at your Postgres
uvicorn app.main:app --reload
```

SQLAlchemy creates missing tables at startup. It does not alter existing tables; apply schema changes to an
existing database manually.

## Tests and quality checks

```bash
pytest                                    # uses in-memory SQLite, no Postgres needed
ruff check .
bandit -r app -ll
pip-audit -r requirements.txt
```

## Project layout

```
app/
  main.py            FastAPI app, router registration, /health
  deps.py            auth dependencies + role checks
  core/              settings, bcrypt + JWT helpers
  db/                SQLAlchemy base + session
  models/            ORM models (8 tables) and enums
  schemas/           Pydantic request/response models
  routers/           auth, jobs, applicants, applications, resumes, interviews, analytics
  services/          pipeline rules, resume storage, row-level access checks
tests/               pytest suite
.github/workflows/   CI/CD pipeline
```

## Roles & permissions

| Action | ADMIN | HR_MANAGER | RECRUITER | INTERVIEWER |
|---|:-:|:-:|:-:|:-:|
| Register users | ✅ | – | – | – |
| Create / edit jobs, applicants, applications, resumes | ✅ | ✅ | ✅ | – |
| Delete jobs / applicants | ✅ | ✅ | – | – |
| Schedule / cancel interviews | ✅ | ✅ | ✅ | – |
| View jobs | ✅ | ✅ | ✅ | ✅ |
| View own interviews + the candidate being interviewed | ✅ | ✅ | ✅ | ✅ (own only) |
| Submit feedback | ✅ | – | – | ✅ (assigned only) |
| Analytics | ✅ | ✅ | – | – |

## API overview

| Module | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| Jobs | `POST/GET /jobs`, `GET/PUT/PATCH/DELETE /jobs/{id}` (filters: `status`, `department`, `location`, `q`) |
| Applicants | `POST/GET /applicants`, `GET/PUT/PATCH/DELETE /applicants/{id}` (search `q`, `skills`, `min_experience`, `max_experience`) |
| Applications | `POST/GET /applications`, `GET /applications/{id}`, `/by-job/{job_id}`, `/by-applicant/{applicant_id}`, `/{id}/history`, `PATCH /{id}/status`, `POST /{id}/withdraw` |
| Resumes | `POST/GET /applicants/{id}/resumes`, `GET /resumes/{id}/download`, `PUT/DELETE /resumes/{id}` |
| Interviews | `POST/GET /interviews`, `GET /interviews/{id}`, `PATCH /{id}/status`, `POST /{id}/cancel`, `POST /{id}/feedback` |
| Analytics | `/analytics/dashboard`, `/applications-by-stage`, `/applicants-per-job`, `/hiring-conversion`, `/interview-success-rate`, `/monthly?year=` |

## Business rules implemented

* One application per applicant per job (checked in code **and** enforced by a DB unique constraint) → `409`.
* Applications are only accepted for jobs with status `OPEN`.
* Pipeline: `APPLIED → SCREENING → SHORTLISTED → INTERVIEW → SELECTED → OFFERED → HIRED`;
  `REJECTED` / `WITHDRAWN` are possible from any non-final stage. Skipping stages or leaving a final
  stage returns `409`. Every change is stored in `application_stage_history` (who, when, why).
* Scheduling an interview for a `SHORTLISTED` application moves it to `INTERVIEW` automatically.
* Rejecting/withdrawing an application cancels its scheduled interviews.
* A job with applications cannot be deleted (close it instead). Deleting an applicant also removes their
  applications, interviews and resume files.
* Resumes: PDF/DOC/DOCX only, size limit `MAX_UPLOAD_MB`, file signature checked, stored under random names.

## Security notes

* Passwords hashed with bcrypt; JWT access tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES`.
* `SECRET_KEY` has no default - the app will not start without it.
* Roles are read from the database on every request, so deactivating/demoting a user takes effect at once.
* Registration is closed to the public after the first (admin) user, so nobody can self-assign a role.
* Container runs as a non-root user; Trivy scans the image in CI before it is pushed to GHCR.

## CI/CD (GitHub Actions)

`Ruff → Pytest → Bandit + pip-audit → Docker build → Trivy scan → push to GHCR` (push to GHCR only on `main`).
The image is published as `ghcr.io/<owner>/<repo>:latest` and `:sha-<commit>`.

## Changing the database schema

Update the SQLAlchemy models and apply the corresponding schema changes manually to existing databases.
New tables are created automatically at application startup.
