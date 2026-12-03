from datetime import UTC, datetime, timedelta


def _future():
    return (datetime.now(UTC) + timedelta(days=3)).isoformat()


def _shortlist(client, admin, application_id):
    for stage in ("SCREENING", "SHORTLISTED"):
        assert client.patch(
            f"/applications/{application_id}/status", json={"status": stage}, headers=admin
        ).status_code == 200


def test_cannot_schedule_before_shortlist(client, admin, make_user, application):
    iv_id, _ = make_user("iv@abctech.com", "INTERVIEWER")
    r = client.post(
        "/interviews",
        json={"application_id": application["id"], "interviewer_id": iv_id, "scheduled_at": _future()},
        headers=admin,
    )
    assert r.status_code == 409


def test_past_interview_rejected(client, admin, make_user, application):
    iv_id, _ = make_user("iv@abctech.com", "INTERVIEWER")
    _shortlist(client, admin, application["id"])
    past = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    r = client.post(
        "/interviews",
        json={"application_id": application["id"], "interviewer_id": iv_id, "scheduled_at": past},
        headers=admin,
    )
    assert r.status_code == 422


def test_interview_flow_feedback_and_analytics(client, admin, make_user, application):
    iv_id, iv_headers = make_user("iv@abctech.com", "INTERVIEWER")
    _, other_iv = make_user("other@abctech.com", "INTERVIEWER")
    _shortlist(client, admin, application["id"])

    r = client.post(
        "/interviews",
        json={
            "application_id": application["id"],
            "interviewer_id": iv_id,
            "scheduled_at": _future(),
            "interview_type": "TECHNICAL",
        },
        headers=admin,
    )
    assert r.status_code == 201, r.text
    interview_id = r.json()["id"]

    # scheduling auto-moved the application to INTERVIEW
    assert client.get(f"/applications/{application['id']}", headers=admin).json()["status"] == "INTERVIEW"

    # interviewer sees only their own interviews and the candidate they interview
    assert len(client.get("/interviews", headers=iv_headers).json()) == 1
    assert client.get("/interviews", headers=other_iv).json() == []
    assert client.get(f"/interviews/{interview_id}", headers=other_iv).status_code == 403
    assert client.get(f"/applicants/{application['applicant_id']}", headers=iv_headers).status_code == 200
    assert client.get(f"/applicants/{application['applicant_id']}", headers=other_iv).status_code == 403

    fb = {"rating": 4, "comments": "Good knowledge of Python and REST APIs.", "recommendation": "SELECTED"}
    assert client.post(f"/interviews/{interview_id}/feedback", json=fb, headers=other_iv).status_code == 403
    assert client.post(f"/interviews/{interview_id}/feedback", json={**fb, "rating": 9}, headers=iv_headers).status_code == 422
    assert client.post(f"/interviews/{interview_id}/feedback", json=fb, headers=iv_headers).status_code == 201
    assert client.post(f"/interviews/{interview_id}/feedback", json=fb, headers=iv_headers).status_code == 409
    assert client.get(f"/interviews/{interview_id}", headers=iv_headers).json()["status"] == "COMPLETED"

    # analytics (managers only)
    assert client.get("/analytics/dashboard", headers=iv_headers).status_code == 403
    dash = client.get("/analytics/dashboard", headers=admin).json()
    assert dash == {
        "total_jobs": 1,
        "open_jobs": 1,
        "total_applicants": 1,
        "total_applications": 1,
        "total_interviews": 1,
    }
    stages = client.get("/analytics/applications-by-stage", headers=admin).json()
    assert stages["INTERVIEW"] == 1 and stages["HIRED"] == 0
    per_job = client.get("/analytics/applicants-per-job", headers=admin).json()
    assert per_job[0]["applications"] == 1
    assert client.get("/analytics/interview-success-rate", headers=admin).json()["success_rate_percent"] == 100.0
    assert client.get("/analytics/hiring-conversion", headers=admin).json()["hired"] == 0
    monthly = client.get("/analytics/monthly", headers=admin).json()
    assert monthly and monthly[0]["applications"] == 1


def test_cancel_interview_and_reject_cancels_pending(client, admin, make_user, application):
    iv_id, _ = make_user("iv@abctech.com", "INTERVIEWER")
    _shortlist(client, admin, application["id"])
    r = client.post(
        "/interviews",
        json={"application_id": application["id"], "interviewer_id": iv_id, "scheduled_at": _future()},
        headers=admin,
    )
    interview_id = r.json()["id"]
    client.patch(f"/applications/{application['id']}/status", json={"status": "REJECTED"}, headers=admin)
    assert client.get(f"/interviews/{interview_id}", headers=admin).json()["status"] == "CANCELLED"
    assert client.post(f"/interviews/{interview_id}/cancel", headers=admin).status_code == 409


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}
