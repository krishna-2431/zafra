from werkzeug.security import generate_password_hash
from app.extensions import db
from app.models import User
from tests.conftest import login_api


def test_hidden_admin_panel_invisible_and_strictly_protected(client, app):
    secret_path = app.config["ADMIN_PATH"]

    with app.app_context():
        admin = User(
            name="Private Admin",
            email="admin@private.test",
            password_hash=generate_password_hash("UltraStrong@2026"),
            role="admin",
        )
        db.session.add(admin)
        db.session.commit()

    # Standard /admin returns 404
    assert client.get("/admin").status_code == 404
    assert client.get("/admin/dashboard").status_code == 404

    # Public pages must NEVER contain or leak the hidden admin path
    for pub in ("/", "/home", "/restaurants", "/offers", "/login", "/help"):
        html = client.get(pub).get_data(as_text=True)
        assert secret_path not in html
        assert "/admin" not in html.lower()

    # Header links present on /home
    home_html = client.get("/home").get_data(as_text=True)
    for label in ("Home", "Restaurants", "Offers", "Favourites", "Orders", "Addresses", "Help"):
        assert label in home_html

    # Unauthenticated user probing hidden admin pages gets plain 404 (not 403/redirect)
    assert client.get(f"/{secret_path}/dashboard").status_code == 404
    assert client.get(f"/{secret_path}/users").status_code == 404

    # Logged-in customer gets plain 404 on hidden admin pages
    login_api(client, "c1@test.dev", "Pass@1234")
    assert client.get(f"/{secret_path}/dashboard").status_code == 404
    client.post("/api/auth/logout")

    # Logged-in owner gets plain 404 on hidden admin pages
    login_api(client, "o1@test.dev", "Owner@1234")
    assert client.get(f"/{secret_path}/dashboard").status_code == 404
    client.post("/api/auth/logout")

    # Private admin login rejects wrong credentials and accepts real admin
    assert client.get(f"/{secret_path}/login").status_code == 200
    bad = client.post(
        f"/{secret_path}/login",
        data={"email": "admin@private.test", "password": "wrong"},
    )
    assert bad.status_code == 200
    assert "Invalid credentials" in bad.get_data(as_text=True)

    ok = client.post(
        f"/{secret_path}/login",
        data={"email": "admin@private.test", "password": "UltraStrong@2026"},
        follow_redirects=False,
    )
    assert ok.status_code == 302
    for sub in ("dashboard", "users", "restaurants", "orders", "coupons", "tickets"):
        resp = client.get(f"/{secret_path}/{sub}")
        assert resp.status_code == 200, sub
        assert "noindex" in resp.headers.get("X-Robots-Tag", "")
