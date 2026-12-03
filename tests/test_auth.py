def test_first_user_becomes_admin_and_login_works(client, admin):
    r = client.get("/auth/me", headers=admin)
    assert r.status_code == 200
    assert r.json()["email"] == "admin@abctech.com"
    assert "hashed_password" not in r.json()


def test_register_requires_admin_after_bootstrap(client, admin, make_user):
    _, recruiter = make_user("rahul@abctech.com", "RECRUITER")
    body = {"full_name": "New Guy", "email": "new@abctech.com", "password": "StrongPass123"}
    assert client.post("/auth/register", json=body).status_code == 401          # anonymous
    assert client.post("/auth/register", json=body, headers=recruiter).status_code == 403
    assert client.post("/auth/register", json=body, headers=admin).status_code == 201


def test_duplicate_email_rejected(client, admin):
    body = {"full_name": "Dup", "email": "admin@abctech.com", "password": "StrongPass123"}
    assert client.post("/auth/register", json=body, headers=admin).status_code == 409


def test_wrong_password_and_missing_token(client, admin):
    r = client.post("/auth/login", data={"username": "admin@abctech.com", "password": "wrong-pass"})
    assert r.status_code == 401
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_weak_password_rejected(client):
    r = client.post(
        "/auth/register", json={"full_name": "Weak", "email": "w@x.com", "password": "short"}
    )
    assert r.status_code == 422
