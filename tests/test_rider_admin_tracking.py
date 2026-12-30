import re
from werkzeug.security import generate_password_hash
from app.extensions import db, socketio
from app.models import Address, Dish, DishAddon, Order, User
from app.services import geo_service
from tests.conftest import login_api


def _csrf_token(client, url):
    html = client.get(url).get_data(as_text=True)
    m = re.search(r'name="csrf-token"\s+content="([^"]+)"', html) or re.search(
        r'name="csrf_token"\s+value="([^"]+)"', html
    )
    assert m, f"CSRF token not found on {url}"
    return m.group(1)


def test_polyline_decoder_and_fallback_route():
    pts = geo_service.decode_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@")
    assert len(pts) == 3
    assert abs(pts[0][0] - 38.5) < 0.01 and abs(pts[0][1] - (-120.2)) < 0.01
    assert abs(pts[2][0] - 43.252) < 0.01 and abs(pts[2][1] - (-126.453)) < 0.01

    route = geo_service.get_route_with_fallback((16.5062, 80.6480), (16.5190, 80.6305), api_key="")
    assert route["source"] == "fallback"
    assert len(route["points"]) >= 10
    assert route["distance_km"] > 0


def test_rider_pin_flow_isolation_and_admin_order_lookup(client, app):
    secret_path = app.config["ADMIN_PATH"]

    with app.app_context():
        admin = User(
            name="Private Admin",
            email="admin-track@private.test",
            password_hash=generate_password_hash("UltraStrong@2026"),
            role="admin",
        )
        db.session.add(admin)
        db.session.commit()
        bc = Dish.query.filter_by(slug="butter-chicken").first()
        med = DishAddon.query.filter_by(name="Medium").first()
        addr = Address.query.first()
        bc_id, med_id, addr_id = bc.id, med.id, addr.id

    # Place two orders as c1
    login_api(client, "c1@test.dev", "Pass@1234")
    client.post("/api/cart/items", json={"dish_id": bc_id, "quantity": 1, "addon_ids": [med_id]})
    o1 = client.post("/api/orders", json={"address_id": addr_id, "payment_method": "cod"}).get_json()["data"]["order"]
    assert "rider_pin" not in o1  # Customer must NOT receive rider_pin

    client.post("/api/cart/items", json={"dish_id": bc_id, "quantity": 1, "addon_ids": [med_id]})
    o2 = client.post("/api/orders", json={"address_id": addr_id, "payment_method": "cod"}).get_json()["data"]["order"]

    # Customer can load their own route
    assert client.get(f"/api/orders/{o1['id']}/route").status_code == 200
    assert client.get(f"/api/orders/{o1['id']}").get_json()["data"]["order"].get("rider_pin") is None
    client.post("/api/auth/logout")

    with app.app_context():
        pin1 = db.session.get(Order, o1["id"]).rider_pin
        assert pin1 and len(pin1) == 6 and pin1.isdigit()

    # Owner sees rider_pin on owner order detail page and advances order to ready_for_pickup
    login_api(client, "o1@test.dev", "Owner@1234")
    owner_html = client.get(f"/owner/orders/{o1['id']}").get_data(as_text=True)
    assert pin1 in owner_html
    assert "/rider" in owner_html
    assert client.patch(f"/api/owner/orders/{o1['id']}/status", json={"status": "confirmed"}).status_code == 200
    assert client.patch(f"/api/owner/orders/{o1['id']}/status", json={"status": "preparing"}).status_code == 200
    assert client.patch(f"/api/owner/orders/{o1['id']}/status", json={"status": "ready_for_pickup"}).status_code == 200
    client.post("/api/auth/logout")

    # Separate rider browser session
    rider_client = app.test_client()
    token = _csrf_token(rider_client, "/rider")
    # Wrong PIN fails
    bad = rider_client.post(
        "/rider",
        data={"csrf_token": token, "order_number": o1["order_number"], "rider_pin": "000000"},
        follow_redirects=True,
    )
    assert "Invalid order number or rider PIN" in bad.get_data(as_text=True)
    assert rider_client.get(f"/rider/track/{o1['id']}").status_code == 302

    # Valid Order # + PIN unlocks ONLY o1 (not o2)
    ok = rider_client.post(
        "/rider",
        data={"csrf_token": token, "order_number": o1["order_number"], "rider_pin": pin1},
        follow_redirects=True,
    )
    assert ok.status_code == 200
    assert o1["order_number"] in ok.get_data(as_text=True)
    assert rider_client.get(f"/rider/track/{o2['id']}").status_code == 302
    assert rider_client.post(f"/api/orders/{o2['id']}/rider/location", json={"lat": 16.51, "lng": 80.64}).status_code == 404

    # Rider pushes live GPS & gets route & joins WebSocket room
    r_gps = rider_client.post(f"/api/orders/{o1['id']}/rider/location", json={"lat": 16.512, "lng": 80.641})
    assert r_gps.status_code == 200
    assert r_gps.get_json()["data"]["geo"]["rider"]["lat"] == 16.512
    assert rider_client.get(f"/api/orders/{o1['id']}/route").status_code == 200

    r_sio = socketio.test_client(app, flask_test_client=rider_client)
    r_sio.emit("join_order", {"order_id": o1["id"]})
    assert any(ev["name"] == "order_update" for ev in r_sio.get_received())
    r_sio.disconnect()

    # Rider marks out_for_delivery -> delivered (COD becomes paid)
    r_token = _csrf_token(rider_client, f"/rider/track/{o1['id']}")
    assert rider_client.post(
        f"/rider/track/{o1['id']}/status",
        data={"csrf_token": r_token, "status": "out_for_delivery"},
    ).status_code == 302
    assert rider_client.post(
        f"/rider/track/{o1['id']}/status",
        data={"csrf_token": r_token, "status": "delivered"},
    ).status_code == 302
    with app.app_context():
        updated = db.session.get(Order, o1["id"])
        assert updated.status == "delivered"
        assert updated.payment_status == "paid"

    # Admin hidden /track returns 404 to non-admin, works for admin by order number
    assert rider_client.get(f"/{secret_path}/track?order_number={o1['order_number']}").status_code == 404

    admin_client = app.test_client()
    a_token = _csrf_token(admin_client, f"/{secret_path}/login")
    admin_client.post(
        f"/{secret_path}/login",
        data={"csrf_token": a_token, "email": "admin-track@private.test", "password": "UltraStrong@2026"},
    )
    a_html = admin_client.get(f"/{secret_path}/track?order_number={o1['order_number']}").get_data(as_text=True)
    assert "tracking-map" in a_html
    assert pin1 in a_html
    missing = admin_client.get(f"/{secret_path}/track?order_number=ZF-DOES-NOT-EXIST").get_data(as_text=True)
    assert "No order found" in missing
