import re
from app.models import User


def test_registration_login_logout_and_role_integrity(client, app):
    r = client.post("/api/auth/register", json={
        "name": "New Customer",
        "email": "new@test.dev",
        "password": "Password@123",
        "confirm_password": "Password@123",
        "role": "owner",  # Browser attempt to escalate role must be ignored
    })
    assert r.status_code == 201
    assert r.get_json()["data"]["user"]["role"] == "customer"

    # Duplicate email blocked
    dup = client.post("/api/auth/register", json={
        "name": "Dup",
        "email": "new@test.dev",
        "password": "Password@123",
        "confirm_password": "Password@123",
    })
    assert dup.status_code == 409

    assert client.post("/api/auth/logout").status_code == 200
    assert client.post("/api/auth/login", json={"email": "new@test.dev", "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "new@test.dev", "password": "Password@123"}).status_code == 200

    # Protected customer and owner routes
    client.post("/api/auth/logout")
    assert client.get("/cart").status_code == 302
    assert client.get("/owner/dashboard").status_code == 302

    # Customer cannot access owner dashboard
    client.post("/api/auth/login", json={"email": "c1@test.dev", "password": "Pass@1234"})
    assert client.get("/owner/dashboard").status_code == 403
    assert client.get("/api/owner/dashboard").status_code == 403


def test_csrf_enforced_when_enabled(csrf_app):
    c = csrf_app.test_client()
    # Missing CSRF token rejected on mutating API request
    resp = c.post("/api/auth/login", json={"email": "c1@test.dev", "password": "Pass@1234"})
    assert resp.status_code == 403

    # With valid CSRF token from page meta tag, succeeds
    html = c.get("/login").get_data(as_text=True)
    m = re.search(r'name="csrf-token" content="([^"]+)"', html)
    assert m
    ok = c.post(
        "/api/auth/login",
        json={"email": "c1@test.dev", "password": "Pass@1234"},
        headers={"X-CSRFToken": m.group(1)},
    )
    assert ok.status_code == 200
