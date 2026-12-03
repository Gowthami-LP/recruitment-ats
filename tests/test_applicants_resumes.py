import io

from tests.conftest import APPLICANT


def test_applicant_search_and_filters(client, admin, applicant):
    assert len(client.get("/applicants?q=priya", headers=admin).json()) == 1
    assert len(client.get("/applicants?skills=python,docker", headers=admin).json()) == 1
    assert client.get("/applicants?skills=java", headers=admin).json() == []
    assert len(client.get("/applicants?min_experience=2&max_experience=4", headers=admin).json()) == 1
    assert client.get("/applicants?min_experience=5", headers=admin).json() == []


def test_duplicate_applicant_email(client, admin, applicant):
    assert client.post("/applicants", json=APPLICANT, headers=admin).status_code == 409


def test_applicant_validation(client, admin):
    assert client.post("/applicants", json={**APPLICANT, "phone": "abc"}, headers=admin).status_code == 422
    assert client.post("/applicants", json={**APPLICANT, "experience_years": -1}, headers=admin).status_code == 422


def test_patch_applicant(client, admin, applicant):
    r = client.patch(f"/applicants/{applicant['id']}", json={"experience_years": 5}, headers=admin)
    assert r.status_code == 200 and r.json()["experience_years"] == 5


def test_resume_upload_download_delete(client, admin, applicant):
    aid = applicant["id"]
    pdf = io.BytesIO(b"%PDF-1.4 fake pdf content")
    r = client.post(
        f"/applicants/{aid}/resumes", headers=admin, files={"file": ("cv.pdf", pdf, "application/pdf")}
    )
    assert r.status_code == 201, r.text
    rid = r.json()["id"]

    d = client.get(f"/resumes/{rid}/download", headers=admin)
    assert d.status_code == 200 and d.content.startswith(b"%PDF")
    assert len(client.get(f"/applicants/{aid}/resumes", headers=admin).json()) == 1

    docx = io.BytesIO(b"PK\x03\x04 fake docx")
    r = client.put(f"/resumes/{rid}", headers=admin, files={"file": ("new.docx", docx, "application/octet-stream")})
    assert r.status_code == 200 and r.json()["original_filename"] == "new.docx"

    assert client.delete(f"/resumes/{rid}", headers=admin).status_code == 204
    assert client.get(f"/resumes/{rid}/download", headers=admin).status_code == 404


def test_resume_rejects_bad_files(client, admin, applicant):
    url = f"/applicants/{applicant['id']}/resumes"
    exe = io.BytesIO(b"MZ binary")
    assert client.post(url, headers=admin, files={"file": ("virus.exe", exe, "application/pdf")}).status_code == 415
    fake = io.BytesIO(b"not really a pdf")
    assert client.post(url, headers=admin, files={"file": ("fake.pdf", fake, "application/pdf")}).status_code == 415
    empty = io.BytesIO(b"")
    assert client.post(url, headers=admin, files={"file": ("empty.pdf", empty, "application/pdf")}).status_code == 400


def test_resume_too_large(client, admin, applicant, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "MAX_UPLOAD_MB", 1)
    big = io.BytesIO(b"%PDF" + b"0" * (1024 * 1024 + 10))
    r = client.post(
        f"/applicants/{applicant['id']}/resumes", headers=admin, files={"file": ("big.pdf", big, "application/pdf")}
    )
    assert r.status_code == 413
