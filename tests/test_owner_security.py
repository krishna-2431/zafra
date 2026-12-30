from app.models import Address, Category, Dish, DishAddon, Restaurant
from tests.conftest import login_api


def test_owner_isolation_and_menu_order_management(client, app):
    with app.app_context():
        r1 = Restaurant.query.filter_by(slug="spice-kitchen").first()
        r2 = Restaurant.query.filter_by(slug="green-dosa").first()
        cat1 = Category.query.filter_by(restaurant_id=r1.id).first()
        d_r2 = Dish.query.filter_by(restaurant_id=r2.id).first()
        bc = Dish.query.filter_by(slug="butter-chicken").first()
        med = DishAddon.query.filter_by(name="Medium").first()
        addr = Address.query.first()
        ids = (cat1.id, d_r2.id, bc.id, med.id, addr.id)
    cat1_id, d_r2_id, bc_id, med_id, addr_id = ids

    # Place an order at r1 as customer
    login_api(client, "c1@test.dev", "Pass@1234")
    client.post("/api/cart/items", json={"dish_id": bc_id, "quantity": 1, "addon_ids": [med_id]})
    oid = client.post("/api/orders", json={"address_id": addr_id, "payment_method": "cod"}).get_json()["data"]["order"]["id"]
    client.post("/api/auth/logout")

    # Owner 2 (r2) cannot manage r1's order or dish
    login_api(client, "o2@test.dev", "Owner@1234")
    assert client.get("/api/owner/orders").get_json()["data"]["orders"] == []
    assert client.patch(f"/api/owner/orders/{oid}/status", json={"status": "confirmed"}).status_code == 404
    assert client.patch(f"/api/owner/dishes/{bc_id}", json={"is_available": False}).status_code == 404
    assert client.delete(f"/api/owner/dishes/{bc_id}").status_code == 404
    client.post("/api/auth/logout")

    # Owner 1 (r1) sees dashboard, manages own dishes and orders
    login_api(client, "o1@test.dev", "Owner@1234")
    for url in ("/owner/dashboard", "/owner/menu", "/owner/menu/add", "/owner/orders", f"/owner/orders/{oid}"):
        assert client.get(url).status_code == 200, url

    dash = client.get("/api/owner/dashboard").get_json()["data"]
    assert dash["total_orders"] == 1

    created = client.post("/api/owner/dishes", json={
        "name": "Paneer Kadhai",
        "category_id": cat1_id,
        "price_rupees": "310",
        "description": "Bell pepper and fresh spice cottage cheese curry",
        "is_veg": True,
    })
    assert created.status_code == 201
    new_dish_id = created.get_json()["data"]["dish"]["id"]
    assert client.patch(f"/api/owner/dishes/{new_dish_id}", json={"is_available": False}).status_code == 200
    assert client.delete(f"/api/owner/dishes/{new_dish_id}").status_code == 200
    assert client.patch(f"/api/owner/dishes/{d_r2_id}", json={"is_available": False}).status_code == 404
