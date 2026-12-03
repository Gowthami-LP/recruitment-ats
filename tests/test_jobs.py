from tests.conftest import JOB


def test_job_crud(client, admin, job):
    jid = job["id"]
    assert client.get(f"/jobs/{jid}", headers=admin).json()["title"] == JOB["title"]
    assert len(client.get("/jobs", headers=admin).json()) == 1

    r = client.patch(f"/jobs/{jid}", json={"status": "ON_HOLD"}, headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "ON_HOLD"

    r = client.put(f"/jobs/{jid}", json={**JOB, "title": "Senior Dev"}, headers=admin)
    assert r.json()["title"] == "Senior Dev"

    assert client.delete(f"/jobs/{jid}", headers=admin).status_code == 204
    assert client.get(f"/jobs/{jid}", headers=admin).status_code == 404


def test_job_validation(client, admin):
    bad = {**JOB, "experience_min": 5, "experience_max": 2}
    assert client.post("/jobs", json=bad, headers=admin).status_code == 422
    assert client.post("/jobs", json={**JOB, "experience_min": -1}, headers=admin).status_code == 422


def test_patch_cannot_break_ranges(client, admin, job):
    r = client.patch(f"/jobs/{job['id']}", json={"experience_max": 1}, headers=admin)
    assert r.status_code == 422
    assert client.get(f"/jobs/{job['id']}", headers=admin).json()["experience_max"] == 4


def test_interviewer_cannot_create_job(client, make_user):
    _, interviewer = make_user("iv@abctech.com", "INTERVIEWER")
    assert client.post("/jobs", json=JOB, headers=interviewer).status_code == 403


def test_filters(client, admin, job):
    assert len(client.get("/jobs?location=bengaluru", headers=admin).json()) == 1
    assert client.get("/jobs?status=CLOSED", headers=admin).json() == []
    assert len(client.get("/jobs?q=fastapi", headers=admin).json()) == 1


def test_requires_auth(client):
    assert client.get("/jobs").status_code == 401
