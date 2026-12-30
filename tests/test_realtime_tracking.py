from app.extensions import socketio
from app.models import Address, Dish, DishAddon
from app.services import geo_service
from tests.conftest import login_api


def test_geo_coordinates_validation_and_live_rider_location(client, app):
    assert geo_service.haversine_km(12.9784, 77.6408, 12.9352, 77.6245) > 4.0
    assert geo_service.validate_coords(999, 77.6)[1] is not None
    assert geo_service.validate_coords(12.97, 77.64)[0] == (12.97, 77.64)

    with app.app_context():
        bc = Dish.query.filter_by(slug="butter-chicken").first()
        med = DishAddon.query.filter_by(name="Medium").first()
        addr = Address.query.first()
        bc_id, med_id, addr_id = bc.id, med.id, addr.id

    login_api(client, "c1@test.dev", "Pass@1234")
    client.post("/api/cart/items", json={"dish_id": bc_id, "quantity": 1, "addon_ids": [med_id]})
    oid = client.post("/api/orders", json={"address_id": addr_id, "payment_method": "cod"}).get_json()["data"]["order"]["id"]

    # Tracking page renders Leaflet + Socket.IO hooks
    t_html = client.get(f"/orders/tracking/{oid}").get_data(as_text=True)
    assert "tracking-map" in t_html
    assert "leaflet" in t_html.lower()
    assert "socket.io" in t_html.lower()

    # Customer cannot push raw rider GPS coordinates (owner/admin only)
    assert client.post(f"/api/orders/{oid}/rider/location", json={"lat": 12.97, "lng": 77.63}).status_code == 404
    client.post("/api/auth/logout")

    # Other restaurant owner cannot push GPS to r1's order
    login_api(client, "o2@test.dev", "Owner@1234")
    assert client.post(f"/api/orders/{oid}/rider/location", json={"lat": 12.97, "lng": 77.63}).status_code == 404
    client.post("/api/auth/logout")

    # Assigned restaurant owner pushes valid GPS; out-of-bounds rejected
    login_api(client, "o1@test.dev", "Owner@1234")
    assert client.post(f"/api/orders/{oid}/rider/location", json={"lat": 150, "lng": 77.63}).status_code == 400
    ok = client.post(f"/api/orders/{oid}/rider/location", json={"lat": 12.965, "lng": 77.632})
    assert ok.status_code == 200
    geo = ok.get_json()["data"]["geo"]
    assert geo["rider"]["lat"] == 12.965
    assert geo["rider"]["lng"] == 77.632

    # Customer can read updated rider coordinates
    client.post("/api/auth/logout")
    login_api(client, "c1@test.dev", "Pass@1234")
    detail_geo = client.get(f"/api/orders/{oid}").get_json()["data"]["order"]["geo"]
    assert detail_geo["rider"]["lat"] == 12.965

    # Unauthenticated Socket.IO client rejected from joining order room
    anon_http = app.test_client()
    sio_client = socketio.test_client(app, flask_test_client=anon_http)
    sio_client.emit("join_order", {"order_id": oid})
    received = sio_client.get_received()
    assert any(ev["name"] == "tracking_error" for ev in received), f"got={received}"
    sio_client.disconnect()

    # Another customer Socket.IO client rejected from joining c1's room
    c2_http = app.test_client()
    login_api(c2_http, "c2@test.dev", "Pass@1234")
    c2_sio = socketio.test_client(app, flask_test_client=c2_http)
    c2_sio.emit("join_order", {"order_id": oid})
    assert any(ev["name"] == "tracking_error" for ev in c2_sio.get_received())
    c2_sio.disconnect()

    # Authenticated owning customer CAN join room and receives initial order_update
    auth_sio = socketio.test_client(app, flask_test_client=client)
    auth_sio.emit("join_order", {"order_id": oid})
    auth_events = auth_sio.get_received()
    assert any(ev["name"] == "order_update" for ev in auth_events), f"got={auth_events}"
    auth_sio.disconnect()
