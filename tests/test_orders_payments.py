from app.extensions import db
from app.models import Address, Dish, DishAddon, Order
from tests.conftest import login_api


def test_order_lifecycle_mock_payment_idempotency_and_rating(client, app):
    with app.app_context():
        bc = Dish.query.filter_by(slug="butter-chicken").first()
        med = DishAddon.query.filter_by(name="Medium").first()
        addr = Address.query.first()
        bc_id, med_id, addr_id = bc.id, med.id, addr.id

    login_api(client, "c1@test.dev", "Pass@1234")
    client.post("/api/cart/items", json={"dish_id": bc_id, "quantity": 1, "addon_ids": [med_id]})

    # Invalid address fails
    assert client.post("/api/orders", json={"address_id": 99999, "payment_method": "cod"}).status_code == 404

    # Idempotent order creation
    r1 = client.post("/api/orders", json={"address_id": addr_id, "payment_method": "mock_online", "idempotency_key": "idem-xyz"})
    assert r1.status_code == 201
    oid = r1.get_json()["data"]["order"]["id"]
    r_dup = client.post("/api/orders", json={"address_id": addr_id, "payment_method": "mock_online", "idempotency_key": "idem-xyz"})
    assert r_dup.get_json()["data"]["order"]["id"] == oid

    # Pages render
    assert client.get(f"/payment/mock/{oid}").status_code == 200
    assert client.get(f"/orders/tracking/{oid}").status_code == 200
    assert client.get(f"/orders/{oid}").status_code == 200

    # Mock payment fail then retry success + duplicate payment idempotency
    pf = client.post("/api/payments/mock", json={"order_id": oid, "outcome": "fail", "idempotency_key": "pk-1"})
    assert pf.get_json()["data"]["payment"]["status"] == "failed"

    ps = client.post("/api/payments/mock", json={"order_id": oid, "outcome": "success", "idempotency_key": "pk-2"})
    assert ps.get_json()["data"]["payment"]["status"] == "succeeded"
    ps_dup = client.post("/api/payments/mock", json={"order_id": oid, "outcome": "success", "idempotency_key": "pk-2"})
    assert ps_dup.get_json()["data"]["payment"]["provider_ref"] == ps.get_json()["data"]["payment"]["provider_ref"]

    # Rating before delivery blocked
    assert client.post(f"/api/orders/{oid}/rating", json={"score": 5}).status_code == 400

    # Snapshot price unaffected when menu price changes
    with app.app_context():
        dish = db.session.get(Dish, bc_id)
        dish.price_paise = 50000
        db.session.commit()
    detail = client.get(f"/api/orders/{oid}").get_json()["data"]["order"]
    assert detail["items"][0]["unit_price_paise"] == 30000

    # Another customer cannot view or cancel this order
    client.post("/api/auth/logout")
    login_api(client, "c2@test.dev", "Pass@1234")
    assert client.get(f"/api/orders/{oid}").status_code == 404
    assert client.post(f"/api/orders/{oid}/cancel").status_code == 404

    # Owner moves order through valid statuses to delivered
    client.post("/api/auth/logout")
    login_api(client, "o1@test.dev", "Owner@1234")
    # Invalid jump confirmed -> delivered rejected
    assert client.patch(f"/api/owner/orders/{oid}/status", json={"status": "delivered"}).status_code == 400
    for st in ("preparing", "ready_for_pickup", "out_for_delivery", "delivered"):
        res = client.patch(f"/api/owner/orders/{oid}/status", json={"status": st})
        assert res.status_code == 200, st

    # Customer rates once after delivery; duplicate blocked
    client.post("/api/auth/logout")
    login_api(client, "c1@test.dev", "Pass@1234")
    assert client.post(f"/api/orders/{oid}/rating", json={"score": 5, "comment": "Great"}).status_code == 201
    assert client.post(f"/api/orders/{oid}/rating", json={"score": 4}).status_code == 409
    assert client.get(f"/api/orders/{oid}").get_json()["data"]["order"]["has_rating"] is True

    # Verify restaurant rating recomputed genuinely
    r_info = client.get(f"/api/restaurants/{detail['restaurant_id']}").get_json()["data"]["restaurant"]
    assert r_info["avg_rating"] == 5.0
    assert r_info["rating_count"] == 1
