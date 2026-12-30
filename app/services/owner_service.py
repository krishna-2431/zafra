from datetime import datetime, timezone
from sqlalchemy import func
from app.extensions import db
from app.models import (
    Category,
    Dish,
    DishAddon,
    DishAddonGroup,
    Order,
    OrderItem,
    Restaurant,
    RestaurantOwner,
    User,
)
from app.services import order_service
from app.utils.formatting import clean_multiline, clean_text, format_inr, parse_int, slugify


class OwnerError(Exception):
    def __init__(self, message: str, status_code: int = 400, fields: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.fields = fields or {}


def get_owner_restaurant(user: User) -> Restaurant | None:
    link = RestaurantOwner.query.filter_by(user_id=user.id).order_by(RestaurantOwner.is_primary.desc(), RestaurantOwner.id).first()
    return link.restaurant if link else None


def require_owner_restaurant(user: User) -> Restaurant:
    restaurant = get_owner_restaurant(user)
    if restaurant is None:
        raise OwnerError("No restaurant is assigned to this owner account.", 403)
    return restaurant


def get_dashboard_metrics(restaurant: Restaurant) -> dict:
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    all_orders = Order.query.filter_by(restaurant_id=restaurant.id).all()
    total_orders = len(all_orders)
    today_orders = sum(
        1 for o in all_orders
        if o.created_at and (o.created_at.replace(tzinfo=timezone.utc) if o.created_at.tzinfo is None else o.created_at) >= today_start
    )
    completed_orders = sum(1 for o in all_orders if o.status == "delivered")
    pending_orders = sum(
        1 for o in all_orders if o.status in ("placed", "confirmed", "preparing", "ready_for_pickup", "out_for_delivery")
    )
    revenue_paise = sum(o.total_paise for o in all_orders if o.status == "delivered")

    recent_orders = (
        Order.query.filter_by(restaurant_id=restaurant.id)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(8)
        .all()
    )

    best_sellers_rows = (
        db.session.query(OrderItem.dish_name, func.sum(OrderItem.quantity).label("qty"), func.sum(OrderItem.line_total_paise).label("rev"))
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.restaurant_id == restaurant.id, Order.status != "cancelled")
        .group_by(OrderItem.dish_name)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(5)
        .all()
    )

    dishes = Dish.query.filter_by(restaurant_id=restaurant.id).all()
    available_count = sum(1 for d in dishes if d.is_available)

    return {
        "restaurant": restaurant.to_dict(),
        "total_orders": total_orders,
        "today_orders": today_orders,
        "completed_orders": completed_orders,
        "pending_orders": pending_orders,
        "revenue_paise": revenue_paise,
        "revenue_display": format_inr(revenue_paise),
        "total_dishes": len(dishes),
        "available_dishes": available_count,
        "unavailable_dishes": len(dishes) - available_count,
        "recent_orders": [o.to_dict() for o in recent_orders],
        "best_sellers": [
            {"dish_name": name, "quantity": int(qty or 0), "revenue_display": format_inr(int(rev or 0))}
            for name, qty, rev in best_sellers_rows
        ],
    }


def _parse_rupees_to_paise(raw) -> int | None:
    text = str(raw if raw is not None else "").strip().replace(",", "").replace("₹", "")
    if not text:
        return None
    if "." in text:
        parts = text.split(".")
        if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit() or len(parts[1]) > 2:
            return None
        rupees = int(parts[0])
        paise_part = int(parts[1].ljust(2, "0"))
        total = rupees * 100 + paise_part
    elif text.isdigit():
        total = int(text) * 100
    else:
        return None
    return total if total > 0 else None


def create_dish(restaurant: Restaurant, payload: dict) -> Dish:
    fields = {}
    name = clean_text(payload.get("name"), 140)
    if len(name) < 2:
        fields["name"] = "Enter a dish name."

    category_id = parse_int(payload.get("category_id"), 1, 10**9)
    category = Category.query.filter_by(id=category_id, restaurant_id=restaurant.id).first() if category_id else None
    new_cat_name = clean_text(payload.get("new_category_name", ""), 100)
    if category is None and new_cat_name:
        cat_slug = slugify(new_cat_name, 100)
        category = Category.query.filter_by(restaurant_id=restaurant.id, slug=cat_slug).first()
        if category is None:
            category = Category(restaurant_id=restaurant.id, name=new_cat_name, slug=cat_slug, sort_order=99)
            db.session.add(category)
            db.session.flush()
    if category is None:
        fields["category_id"] = "Select a valid category."

    price_paise = payload.get("price_paise")
    if price_paise is not None:
        price_paise = parse_int(price_paise, 100, 10**7)
    else:
        price_paise = _parse_rupees_to_paise(payload.get("price_rupees"))
    if price_paise is None:
        fields["price_rupees"] = "Enter a valid positive price in ₹."

    description = clean_multiline(payload.get("description", ""), 400)
    if len(description) < 5:
        fields["description"] = "Add a short dish description."

    prep_time = parse_int(payload.get("prep_time_mins", 20), 5, 180) or 20
    if fields:
        raise OwnerError(next(iter(fields.values())), 400, fields)

    base_slug = slugify(name, 120)
    slug = base_slug
    counter = 2
    while Dish.query.filter_by(restaurant_id=restaurant.id, slug=slug).first():
        slug = f"{base_slug}-{counter}"
        counter += 1

    image_url = clean_text(payload.get("image_url", ""), 255) or "/static/images/fallback-dish.svg"
    if not (image_url.startswith("/static/") or image_url.startswith("https://")):
        image_url = "/static/images/fallback-dish.svg"

    dish = Dish(
        restaurant_id=restaurant.id,
        category_id=category.id,
        name=name,
        slug=slug,
        description=description,
        price_paise=price_paise,
        image_url=image_url,
        is_veg=bool(payload.get("is_veg", True)),
        is_bestseller=bool(payload.get("is_bestseller", False)),
        is_available=bool(payload.get("is_available", True)),
        prep_time_mins=prep_time,
    )
    db.session.add(dish)
    db.session.commit()
    return dish


def update_dish(restaurant: Restaurant, dish_id: int, payload: dict) -> Dish:
    dish = Dish.query.filter_by(id=dish_id, restaurant_id=restaurant.id).first()
    if dish is None:
        raise OwnerError("Dish not found.", 404)

    if "name" in payload:
        name = clean_text(payload.get("name"), 140)
        if len(name) < 2:
            raise OwnerError("Enter a valid dish name.", 400, {"name": "Enter a valid dish name."})
        dish.name = name

    if "description" in payload:
        desc = clean_multiline(payload.get("description"), 400)
        if len(desc) < 5:
            raise OwnerError("Enter a dish description.", 400, {"description": "Enter a dish description."})
        dish.description = desc

    if "category_id" in payload and payload.get("category_id"):
        cat_id = parse_int(payload.get("category_id"), 1, 10**9)
        cat = Category.query.filter_by(id=cat_id, restaurant_id=restaurant.id).first()
        if cat is None:
            raise OwnerError("Select a valid category.", 400)
        dish.category_id = cat.id

    if "price_paise" in payload:
        price = parse_int(payload.get("price_paise"), 100, 10**7)
        if price is None:
            raise OwnerError("Price must be positive.", 400)
        dish.price_paise = price
    elif "price_rupees" in payload:
        price = _parse_rupees_to_paise(payload.get("price_rupees"))
        if price is None:
            raise OwnerError("Enter a valid positive price in ₹.", 400)
        dish.price_paise = price

    if "is_veg" in payload:
        dish.is_veg = bool(payload.get("is_veg"))
    if "is_available" in payload:
        dish.is_available = bool(payload.get("is_available"))
    if "is_bestseller" in payload:
        dish.is_bestseller = bool(payload.get("is_bestseller"))
    if "prep_time_mins" in payload:
        pt = parse_int(payload.get("prep_time_mins"), 5, 180)
        if pt is not None:
            dish.prep_time_mins = pt
    if "image_url" in payload:
        img = clean_text(payload.get("image_url"), 255)
        if img.startswith("/static/") or img.startswith("https://"):
            dish.image_url = img

    db.session.commit()
    return dish


def delete_dish(restaurant: Restaurant, dish_id: int) -> None:
    dish = Dish.query.filter_by(id=dish_id, restaurant_id=restaurant.id).first()
    if dish is None:
        raise OwnerError("Dish not found.", 404)
    db.session.delete(dish)
    db.session.commit()


def add_addon_to_dish(restaurant: Restaurant, dish_id: int, payload: dict) -> DishAddonGroup:
    dish = Dish.query.filter_by(id=dish_id, restaurant_id=restaurant.id).first()
    if dish is None:
        raise OwnerError("Dish not found.", 404)

    group_name = clean_text(payload.get("group_name"), 100)
    addon_name = clean_text(payload.get("addon_name"), 100)
    if not group_name or not addon_name:
        raise OwnerError("Provide both group name and option name.", 400)

    price_paise = _parse_rupees_to_paise(payload.get("price_rupees", "0")) if str(payload.get("price_rupees", "0")).strip() not in ("", "0", "0.0", "0.00") else 0
    if price_paise is None:
        price_paise = 0

    group = DishAddonGroup.query.filter_by(dish_id=dish.id, name=group_name).first()
    if group is None:
        is_req = bool(payload.get("is_required", False))
        group = DishAddonGroup(
            dish_id=dish.id,
            name=group_name,
            is_required=is_req,
            min_select=1 if is_req else 0,
            max_select=parse_int(payload.get("max_select", 3), 1, 10) or 3,
        )
        db.session.add(group)
        db.session.flush()

    db.session.add(
        DishAddon(
            group_id=group.id,
            name=addon_name,
            price_paise=price_paise,
            is_veg=bool(payload.get("is_veg", True)),
            is_available=True,
        )
    )
    db.session.commit()
    return group


def update_owner_order_status(user: User, restaurant: Restaurant, order_id: int, new_status: str, note: str = "") -> Order:
    order = Order.query.filter_by(id=order_id, restaurant_id=restaurant.id).first()
    if order is None:
        raise OwnerError("Order not found for your restaurant.", 404)
    try:
        return order_service.transition_order_status(order, new_status, actor=user, note=note)
    except order_service.OrderError as err:
        raise OwnerError(err.message, err.status_code)
