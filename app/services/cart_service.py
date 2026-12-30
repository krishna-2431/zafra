from flask import current_app
from app.extensions import db
from app.models import (
    Cart,
    CartItem,
    CartItemAddon,
    Coupon,
    Dish,
    DishAddon,
    Restaurant,
    User,
)
from app.services import pricing_service
from app.utils.formatting import clean_text, format_inr, parse_int


class CartError(Exception):
    def __init__(self, message: str, status_code: int = 400, code: str | None = None, data: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.data = data


def get_or_create_cart(user: User) -> Cart:
    cart = Cart.query.filter_by(user_id=user.id).first()
    if cart is None:
        cart = Cart(user_id=user.id)
        db.session.add(cart)
        db.session.commit()
    return cart


def _validate_selected_addons(dish: Dish, addon_ids_raw: list) -> list[DishAddon]:
    parsed_ids: list[int] = []
    for raw in addon_ids_raw or []:
        val = parse_int(raw, 1, 10**9)
        if val is not None and val not in parsed_ids:
            parsed_ids.append(val)

    by_group: dict[int, list[DishAddon]] = {}
    selected: list[DishAddon] = []
    valid_groups = {g.id: g for g in dish.addon_groups}
    valid_addons: dict[int, DishAddon] = {}
    for group in dish.addon_groups:
        for addon in group.addons:
            if addon.is_available:
                valid_addons[addon.id] = addon

    for aid in parsed_ids:
        addon = valid_addons.get(aid)
        if addon is None:
            raise CartError("One or more selected add-ons are invalid or unavailable.", 400)
        selected.append(addon)
        by_group.setdefault(addon.group_id, []).append(addon)

    for group_id, group in valid_groups.items():
        chosen = by_group.get(group_id, [])
        min_req = max(group.min_select, 1 if group.is_required else 0)
        if len(chosen) < min_req:
            raise CartError(f"Select at least {min_req} option from {group.name}.", 400)
        if group.max_select and len(chosen) > group.max_select:
            raise CartError(f"Select at most {group.max_select} option(s) from {group.name}.", 400)

    return selected


def build_cart_payload(user: User | None) -> dict:
    empty = {
        "restaurant": None,
        "items": [],
        "item_count": 0,
        "coupon": None,
        "coupon_error": None,
        "subtotal_paise": 0,
        "subtotal_display": format_inr(0),
        "addons_paise": 0,
        "addons_display": format_inr(0),
        "discount_paise": 0,
        "discount_display": format_inr(0),
        "delivery_fee_paise": 0,
        "delivery_fee_display": "Free",
        "tax_rate_percent": int(current_app.config.get("TAX_RATE_BPS", 500)) / 100,
        "tax_paise": 0,
        "tax_display": format_inr(0),
        "total_paise": 0,
        "total_display": format_inr(0),
        "meets_min_order": True,
    }
    if user is None:
        return empty

    cart = Cart.query.filter_by(user_id=user.id).first()
    if cart is None or not cart.items:
        return empty

    restaurant = db.session.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    subtotal_paise = 0
    addons_paise = 0
    item_count = 0
    items_payload = []

    for ci in list(cart.items):
        dish = ci.dish
        if dish is None:
            continue
        addon_list = []
        addons_unit = 0
        for link in ci.selected_addons:
            if link.addon:
                addons_unit += int(link.addon.price_paise)
                addon_list.append(
                    {
                        "id": link.addon.id,
                        "group_name": link.addon.group.name if link.addon.group else "",
                        "name": link.addon.name,
                        "price_paise": link.addon.price_paise,
                        "price_display": "Free" if link.addon.price_paise == 0 else f"+{format_inr(link.addon.price_paise)}",
                    }
                )
        unit_base = int(dish.price_paise)
        line_base = unit_base * ci.quantity
        line_addons = addons_unit * ci.quantity
        line_total = line_base + line_addons
        subtotal_paise += line_base
        addons_paise += line_addons
        item_count += ci.quantity

        items_payload.append(
            {
                "id": ci.id,
                "dish_id": dish.id,
                "name": dish.name,
                "is_veg": dish.is_veg,
                "is_available": dish.is_available,
                "image_url": dish.image_url,
                "unit_price_paise": unit_base,
                "unit_price_display": format_inr(unit_base),
                "addons_unit_paise": addons_unit,
                "quantity": ci.quantity,
                "special_instructions": ci.special_instructions,
                "line_total_paise": line_total,
                "line_total_display": format_inr(line_total),
                "addons": addon_list,
            }
        )

    totals = pricing_service.calculate_totals(
        subtotal_paise=subtotal_paise,
        addons_paise=addons_paise,
        restaurant=restaurant,
        coupon=cart.coupon,
    )
    if totals["coupon_error"] and cart.coupon_id is not None:
        cart.coupon_id = None
        db.session.commit()

    food_total = subtotal_paise + addons_paise
    meets_min = True if not restaurant else food_total >= int(restaurant.min_order_paise)

    return {
        "restaurant": restaurant.to_dict() if restaurant else None,
        "items": items_payload,
        "item_count": item_count,
        "coupon": totals["applied_coupon"].to_dict() if totals["applied_coupon"] else None,
        "coupon_error": totals["coupon_error"],
        "subtotal_paise": totals["subtotal_paise"],
        "subtotal_display": totals["subtotal_display"],
        "addons_paise": totals["addons_paise"],
        "addons_display": totals["addons_display"],
        "discount_paise": totals["discount_paise"],
        "discount_display": totals["discount_display"],
        "delivery_fee_paise": totals["delivery_fee_paise"],
        "delivery_fee_display": totals["delivery_fee_display"],
        "tax_rate_percent": totals["tax_rate_percent"],
        "tax_paise": totals["tax_paise"],
        "tax_display": totals["tax_display"],
        "total_paise": totals["total_paise"],
        "total_display": totals["total_display"],
        "meets_min_order": meets_min,
        "min_order_shortfall_display": (
            format_inr(max(0, restaurant.min_order_paise - food_total))
            if restaurant and not meets_min
            else None
        ),
    }


def clear_cart(user: User) -> dict:
    cart = get_or_create_cart(user)
    CartItem.query.filter_by(cart_id=cart.id).delete()
    cart.restaurant_id = None
    cart.coupon_id = None
    db.session.commit()
    return build_cart_payload(user)


def add_item(
    user: User,
    dish_id_raw,
    quantity_raw=1,
    addon_ids_raw: list | None = None,
    special_instructions: str = "",
    replace_cart: bool = False,
) -> dict:
    max_qty = int(current_app.config.get("MAX_ITEM_QUANTITY", 20))
    dish_id = parse_int(dish_id_raw, 1, 10**9)
    quantity = parse_int(quantity_raw, 1, max_qty)
    if dish_id is None:
        raise CartError("Select a valid dish.", 400)
    if quantity is None:
        raise CartError(f"Quantity must be between 1 and {max_qty}.", 400)

    dish = db.session.get(Dish, dish_id)
    if dish is None or not dish.is_available or not dish.restaurant or not dish.restaurant.is_active:
        raise CartError("That dish is currently unavailable.", 404)
    if not dish.restaurant.is_open:
        raise CartError(f"{dish.restaurant.name} is closed right now.", 400)

    selected_addons = _validate_selected_addons(dish, addon_ids_raw or [])
    cart = get_or_create_cart(user)

    if cart.items and cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        if not replace_cart:
            current_rest = db.session.get(Restaurant, cart.restaurant_id)
            raise CartError(
                f"Your cart has items from {current_rest.name if current_rest else 'another restaurant'}. "
                f"Clear your cart to add items from {dish.restaurant.name}?",
                status_code=409,
                code="restaurant_conflict",
                data={
                    "current_restaurant": current_rest.name if current_rest else "",
                    "new_restaurant": dish.restaurant.name,
                },
            )
        CartItem.query.filter_by(cart_id=cart.id).delete()
        cart.coupon_id = None
        cart.restaurant_id = dish.restaurant_id
        db.session.flush()

    if not cart.restaurant_id:
        cart.restaurant_id = dish.restaurant_id

    note = clean_text(special_instructions, 250)
    selected_id_set = {a.id for a in selected_addons}
    matched_item = None
    for existing in cart.items:
        if existing.dish_id == dish.id and existing.special_instructions == note:
            existing_set = {link.addon_id for link in existing.selected_addons}
            if existing_set == selected_id_set:
                matched_item = existing
                break

    if matched_item is not None:
        new_qty = matched_item.quantity + quantity
        if new_qty > max_qty:
            raise CartError(f"Maximum {max_qty} of {dish.name} allowed per order.", 400)
        matched_item.quantity = new_qty
    else:
        cart_item = CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=quantity,
            special_instructions=note,
        )
        db.session.add(cart_item)
        db.session.flush()
        for addon in selected_addons:
            db.session.add(CartItemAddon(cart_item_id=cart_item.id, addon_id=addon.id))

    db.session.commit()
    return build_cart_payload(user)


def update_item_quantity(user: User, cart_item_id: int, quantity_raw, addon_ids_raw=None) -> dict:
    max_qty = int(current_app.config.get("MAX_ITEM_QUANTITY", 20))
    cart = get_or_create_cart(user)
    ci = CartItem.query.filter_by(id=cart_item_id, cart_id=cart.id).first()
    if ci is None:
        raise CartError("Cart item not found.", 404)

    quantity = parse_int(quantity_raw, 0, max_qty)
    if quantity is None:
        raise CartError(f"Quantity must be between 0 and {max_qty}.", 400)

    if quantity == 0:
        db.session.delete(ci)
        db.session.flush()
        if not CartItem.query.filter_by(cart_id=cart.id).count():
            cart.restaurant_id = None
            cart.coupon_id = None
        db.session.commit()
        return build_cart_payload(user)

    ci.quantity = quantity
    if addon_ids_raw is not None:
        selected_addons = _validate_selected_addons(ci.dish, addon_ids_raw)
        CartItemAddon.query.filter_by(cart_item_id=ci.id).delete()
        for addon in selected_addons:
            db.session.add(CartItemAddon(cart_item_id=ci.id, addon_id=addon.id))

    db.session.commit()
    return build_cart_payload(user)


def remove_item(user: User, cart_item_id: int) -> dict:
    return update_item_quantity(user, cart_item_id, 0)


def apply_coupon(user: User, code: str) -> dict:
    cart = get_or_create_cart(user)
    payload = build_cart_payload(user)
    if not payload["items"]:
        raise CartError("Add dishes to your cart before applying a coupon.", 400)
    food_total = payload["subtotal_paise"] + payload["addons_paise"]
    try:
        coupon = pricing_service.validate_coupon(code, cart.restaurant_id, food_total)
    except pricing_service.PricingError as err:
        raise CartError(err.message, err.status_code)
    cart.coupon_id = coupon.id
    db.session.commit()
    return build_cart_payload(user)


def remove_coupon(user: User) -> dict:
    cart = get_or_create_cart(user)
    cart.coupon_id = None
    db.session.commit()
    return build_cart_payload(user)
