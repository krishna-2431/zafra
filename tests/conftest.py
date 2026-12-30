from datetime import timedelta
import pytest
from werkzeug.security import generate_password_hash
from config import TestingConfig
from app import create_app
from app.extensions import db
from app.models import (
    Address,
    Category,
    Coupon,
    CustomerProfile,
    Dish,
    DishAddon,
    DishAddonGroup,
    Restaurant,
    RestaurantOwner,
    User,
)
from app.utils.formatting import utcnow


class TestCfg(TestingConfig):
    WTF_CSRF_ENABLED = False


@pytest.fixture()
def app():
    application = create_app(TestCfg)
    with application.app_context():
        db.create_all()
        _seed_test_data()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def csrf_app():
    application = create_app(TestingConfig)
    with application.app_context():
        db.create_all()
        _seed_test_data()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def _seed_test_data():
    c1 = User(name="Customer One", email="c1@test.dev", phone="9876543210", password_hash=generate_password_hash("Pass@1234"), role="customer")
    c1.profile = CustomerProfile()
    c2 = User(name="Customer Two", email="c2@test.dev", phone="9876500002", password_hash=generate_password_hash("Pass@1234"), role="customer")
    c2.profile = CustomerProfile()
    o1 = User(name="Owner One", email="o1@test.dev", phone="9845000001", password_hash=generate_password_hash("Owner@1234"), role="owner")
    o2 = User(name="Owner Two", email="o2@test.dev", phone="9845000002", password_hash=generate_password_hash("Owner@1234"), role="owner")
    db.session.add_all([c1, c2, o1, o2])
    db.session.flush()

    r1 = Restaurant(name="Spice Kitchen", slug="spice-kitchen", cuisine="North Indian", area="Indiranagar", cover_image="/static/images/fallback-dish.svg", logo_image="/static/images/fallback-dish.svg", delivery_time_mins=25, delivery_fee_paise=3000, min_order_paise=15000, avg_for_two_paise=50000, is_pure_veg=False, is_featured=True)
    r2 = Restaurant(name="Green Dosa", slug="green-dosa", cuisine="South Indian", area="Jayanagar", cover_image="/static/images/fallback-dish.svg", logo_image="/static/images/fallback-dish.svg", delivery_time_mins=20, delivery_fee_paise=0, min_order_paise=10000, avg_for_two_paise=30000, is_pure_veg=True, is_featured=False)
    db.session.add_all([r1, r2])
    db.session.flush()

    db.session.add_all([
        RestaurantOwner(user_id=o1.id, restaurant_id=r1.id),
        RestaurantOwner(user_id=o2.id, restaurant_id=r2.id),
    ])

    cat1 = Category(restaurant_id=r1.id, name="Mains", slug="mains", sort_order=1)
    cat2 = Category(restaurant_id=r2.id, name="Dosas", slug="dosas", sort_order=1)
    db.session.add_all([cat1, cat2])
    db.session.flush()

    d1 = Dish(restaurant_id=r1.id, category_id=cat1.id, name="Butter Chicken", slug="butter-chicken", description="Creamy smoked chicken", price_paise=30000, is_veg=False, is_bestseller=True, is_available=True)
    d2 = Dish(restaurant_id=r1.id, category_id=cat1.id, name="Unavailable Dish", slug="unavailable", description="Out of stock", price_paise=20000, is_veg=True, is_available=False)
    d3 = Dish(restaurant_id=r2.id, category_id=cat2.id, name="Masala Dosa", slug="masala-dosa", description="Crisp potato dosa", price_paise=12000, is_veg=True, is_available=True)
    db.session.add_all([d1, d2, d3])
    db.session.flush()

    grp_req = DishAddonGroup(dish_id=d1.id, name="Spice level", is_required=True, min_select=1, max_select=1)
    grp_opt = DishAddonGroup(dish_id=d1.id, name="Extras", is_required=False, min_select=0, max_select=2)
    db.session.add_all([grp_req, grp_opt])
    db.session.flush()
    db.session.add_all([
        DishAddon(group_id=grp_req.id, name="Medium", price_paise=0),
        DishAddon(group_id=grp_req.id, name="Spicy", price_paise=0),
        DishAddon(group_id=grp_opt.id, name="Extra Butter", price_paise=5000),
    ])

    now = utcnow()
    db.session.add_all([
        Coupon(code="FLAT50", title="₹50 off", discount_type="flat", discount_value=5000, min_order_paise=20000, valid_from=now - timedelta(days=1), valid_until=now + timedelta(days=30), is_active=True),
        Coupon(code="EXPIRED", title="Old", discount_type="flat", discount_value=5000, min_order_paise=0, valid_from=now - timedelta(days=30), valid_until=now - timedelta(days=1), is_active=True),
    ])

    db.session.add(Address(user_id=c1.id, label="Home", recipient_name="Customer One", phone="9876543210", line1="10 Main Road", city="Bengaluru", pincode="560038", is_default=True))
    db.session.commit()


def login_api(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})
