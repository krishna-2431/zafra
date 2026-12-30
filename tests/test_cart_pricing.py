from app.models import Dish, DishAddon
from tests.conftest import login_api


def test_cart_addons_pricing_and_single_restaurant_rule(client, app):
    with app.app_context():
        bc = Dish.query.filter_by(slug="butter-chicken").first()
        dosa = Dish.query.filter_by(slug="masala-dosa").first()
        unavail = Dish.query.filter_by(slug="unavailable").first()
        med = DishAddon.query.filter_by(name="Medium").first()
        butter = DishAddon.query.filter_by(name="Extra Butter").first()
        ids = (bc.id, dosa.id, unavail.id, med.id, butter.id)
    bc_id, dosa_id, unavail_id, med_id, butter_id = ids

    login_api(client, "c1@test.dev", "Pass@1234")

    # Required addon missing -> 400
    r_missing = client.post("/api/cart/items", json={"dish_id": bc_id, "quantity": 1, "addon_ids": []})
    assert r_missing.status_code == 400

    # Unavailable dish -> 404
    assert client.post("/api/cart/items", json={"dish_id": unavail_id, "quantity": 1}).status_code == 404

    # Add with required + optional addon; tampered prices ignored
    r_add = client.post("/api/cart/items", json={
        "dish_id": bc_id,
        "quantity": 1,
        "addon_ids": [med_id, butter_id],
        "price_paise": 1,
        "total_paise": 1,
    })
    assert r_add.status_code == 200
    cart = r_add.get_json()["data"]["cart"]
    # 30000 base + 5000 addon = 35000 food; tax 5% = 1750; delivery = 3000; total = 39750
    assert cart["subtotal_paise"] == 30000
    assert cart["addons_paise"] == 5000
    assert cart["tax_paise"] == 1750
    assert cart["delivery_fee_paise"] == 3000
    assert cart["total_paise"] == 39750

    # Single-restaurant restriction
    r_conflict = client.post("/api/cart/items", json={"dish_id": dosa_id, "quantity": 1})
    assert r_conflict.status_code == 409
    assert r_conflict.get_json()["code"] == "restaurant_conflict"

    # Update quantity to 2
    ci_id = cart["items"][0]["id"]
    r_upd = client.patch(f"/api/cart/items/{ci_id}", json={"quantity": 2})
    assert r_upd.get_json()["data"]["cart"]["subtotal_paise"] == 60000

    # Expired coupon rejected
    assert client.post("/api/coupons/validate", json={"code": "EXPIRED", "apply": True}).status_code == 400

    # Valid coupon: food=70000, discount=5000, taxable=65000, tax=3250, delivery=3000, total=71250
    r_cp = client.post("/api/coupons/validate", json={"code": "FLAT50", "apply": True})
    assert r_cp.status_code == 200
    c2 = r_cp.get_json()["data"]["cart"]
    assert c2["discount_paise"] == 5000
    assert c2["tax_paise"] == 3250
    assert c2["total_paise"] == 71250

    # Explicit replace_cart=True switches restaurant cleanly
    r_rep = client.post("/api/cart/items", json={"dish_id": dosa_id, "quantity": 1, "replace_cart": True})
    assert r_rep.status_code == 200
    assert r_rep.get_json()["data"]["cart"]["restaurant"]["slug"] == "green-dosa"

    # Remove item clears cart
    dosa_ci = r_rep.get_json()["data"]["cart"]["items"][0]["id"]
    r_del = client.delete(f"/api/cart/items/{dosa_ci}")
    assert r_del.get_json()["data"]["cart"]["item_count"] == 0
