from app.models import Dish, DishAddon, Restaurant
from tests.conftest import login_api


def test_favourites_addresses_profile_support_and_reorder(client, app):
    with app.app_context():
        r1 = Restaurant.query.filter_by(slug="spice-kitchen").first()
        bc = Dish.query.filter_by(slug="butter-chicken").first()
        med = DishAddon.query.filter_by(name="Medium").first()
        r1_id, bc_id, med_id = r1.id, bc.id, med.id

    login_api(client, "c1@test.dev", "Pass@1234")

    # Favourites
    assert client.post(f"/api/favourites/{r1_id}").status_code == 200
    assert len(client.get("/api/favourites").get_json()["data"]["restaurants"]) == 1
    assert client.get("/favourites").status_code == 200
    assert client.delete(f"/api/favourites/{r1_id}").status_code == 200
    assert len(client.get("/api/favourites").get_json()["data"]["restaurants"]) == 0

    # Addresses CRUD
    created = client.post("/api/addresses", json={
        "label": "Work",
        "recipient_name": "Customer One",
        "phone": "9876543210",
        "line1": "20 Office Park",
        "city": "Bengaluru",
        "pincode": "560071",
    })
    assert created.status_code == 201
    aid = created.get_json()["data"]["address"]["id"]
    assert client.patch(f"/api/addresses/{aid}", json={"label": "Studio"}).status_code == 200
    assert client.delete(f"/api/addresses/{aid}").status_code == 200

    # Place COD order and reorder
    client.post("/api/cart/items", json={"dish_id": bc_id, "quantity": 1, "addon_ids": [med_id]})
    default_addr_id = client.get("/api/addresses").get_json()["data"]["addresses"][0]["id"]
    ord_resp = client.post("/api/orders", json={"address_id": default_addr_id, "payment_method": "cod"})
    assert ord_resp.status_code == 201
    oid = ord_resp.get_json()["data"]["order"]["id"]
    assert client.post(f"/api/orders/{oid}/reorder").status_code == 200
    assert client.get("/api/cart").get_json()["data"]["cart"]["item_count"] == 1

    # Support ticket & profile page
    t = client.post("/api/support/tickets", json={"subject": "Late order", "message": "My order is slightly delayed.", "order_id": oid})
    assert t.status_code == 201
    assert client.get("/profile").status_code == 200
    assert client.get("/addresses").status_code == 200
