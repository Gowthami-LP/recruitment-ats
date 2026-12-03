def test_cannot_apply_twice(client, admin, application):
    r = client.post(
        "/applications",
        json={"applicant_id": application["applicant_id"], "job_id": application["job_id"]},
        headers=admin,
    )
    assert r.status_code == 409


def test_cannot_apply_to_closed_job(client, admin, job, applicant):
    client.patch(f"/jobs/{job['id']}", json={"status": "CLOSED"}, headers=admin)
    r = client.post("/applications", json={"applicant_id": applicant["id"], "job_id": job["id"]}, headers=admin)
    assert r.status_code == 409


def test_list_filters(client, admin, application):
    assert len(client.get(f"/applications/by-job/{application['job_id']}", headers=admin).json()) == 1
    assert len(client.get(f"/applications/by-applicant/{application['applicant_id']}", headers=admin).json()) == 1
    assert len(client.get("/applications?status=APPLIED", headers=admin).json()) == 1
    assert client.get("/applications?status=HIRED", headers=admin).json() == []


def test_pipeline_happy_path_and_history(client, admin, application):
    aid = application["id"]
    for stage in ("SCREENING", "SHORTLISTED", "INTERVIEW", "SELECTED", "OFFERED", "HIRED"):
        r = client.patch(f"/applications/{aid}/status", json={"status": stage, "reason": "ok"}, headers=admin)
        assert r.status_code == 200, r.text
        assert r.json()["status"] == stage
    history = client.get(f"/applications/{aid}/history", headers=admin).json()
    assert [h["to_status"] for h in history][0] == "APPLIED"
    assert history[-1]["to_status"] == "HIRED" and len(history) == 7


def test_invalid_transition_blocked(client, admin, application):
    r = client.patch(f"/applications/{application['id']}/status", json={"status": "HIRED"}, headers=admin)
    assert r.status_code == 409


def test_final_stage_is_final(client, admin, application):
    aid = application["id"]
    client.patch(f"/applications/{aid}/status", json={"status": "REJECTED", "reason": "No fit"}, headers=admin)
    r = client.patch(f"/applications/{aid}/status", json={"status": "SCREENING"}, headers=admin)
    assert r.status_code == 409


def test_withdraw(client, admin, application):
    r = client.post(f"/applications/{application['id']}/withdraw", headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "WITHDRAWN"


def test_delete_job_with_applications_blocked(client, admin, application):
    assert client.delete(f"/jobs/{application['job_id']}", headers=admin).status_code == 409


def test_delete_applicant_cascades(client, admin, application):
    assert client.delete(f"/applicants/{application['applicant_id']}", headers=admin).status_code == 204
    assert client.get(f"/applications/{application['id']}", headers=admin).status_code == 404
