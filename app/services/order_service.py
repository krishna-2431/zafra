import secrets
from app.extensions import db
from app.models import (
    Address,
    Cart,
    CartItem,
    Coupon,
    Dish,
    Order,
    OrderItem,
    OrderItemAddon,
    OrderStatusHistory,
    Payment,
    Rating,
    Restaurant,
    User,
)
from app.services import cart_service, pricing_service, restaurant_service
from app.utils.formatting import clean_multiline, clean_text, parse_int, utcnow


VALID_TRANSITIONS = {
    "placed": {"confirmed", "cancelled"},
    "confirmed": {"preparing", "cancelled"},
    "preparing": {"ready_for_pickup", "cancelled"},
    "ready_for_pickup": {"out_for_delivery"},
    "out_for_delivery": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}

CUSTOMER_CANCELLABLE = {"placed", "confirmed"}


class OrderError(Exception):
    def __init__(self, message: str, status_code: int = 400, fields: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.fields = fields or {}


def _generate_rider_pin() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


def _generate_order_number() -> str:
    stamp = utcnow().strftime("%y%m%d")
    for _ in range(10):
        candidate = f"ZF-{stamp}-{secrets.token_hex(2).upper()}"
        if not Order.query.filter_by(order_number=candidate).first():
            return candidate
    return f"ZF-{stamp}-{secrets.token_hex(4).upper()}"


def create_order_from_cart(user: User, payload: dict) -> Order:
    idem_key = clean_text(payload.get("idempotency_key"), 80)
    if idem_key:
        existing = Order.query.filter_by(idempotency_key=idem_key, user_id=user.id).first()
        if existing is not None:
            return existing

    fields = {}
    address_id = parse_int(payload.get("address_id"), 1, 10**9)
    if address_id is None:
        fields["address_id"] = "Select a delivery address."
        raise OrderError(fields["address_id"], 400, fields)

    address = Address.query.filter_by(id=address_id, user_id=user.id).first()
    if address is None:
        raise OrderError("Selected address was not found.", 404, {"address_id": "Select a valid saved address."})

    payment_method = clean_text(payload.get("payment_method", "cod"), 24).lower()
    if payment_method not in ("cod", "mock_online"):
        raise OrderError("Choose Cash on Delivery or Mock Online Payment.", 400, {"payment_method": "Invalid payment method."})

    notes = clean_multiline(payload.get("notes", ""), 300)
    cart = Cart.query.filter_by(user_id=user.id).first()
    if cart is None or not cart.items:
        raise OrderError("Your cart is empty.", 400)

    restaurant = db.session.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    if restaurant is None or not restaurant.is_active:
        raise OrderError("This restaurant is no longer available.", 409)
    if not restaurant.is_open:
        raise OrderError(f"{restaurant.name} is currently closed.", 409)

    subtotal_paise = 0
    addons_paise = 0
    order_items: list[OrderItem] = []

    for ci in cart.items:
        dish = db.session.get(Dish, ci.dish_id)
        if dish is None or not dish.is_available or dish.restaurant_id != restaurant.id:
            raise OrderError(
                f"{ci.dish.name if ci.dish else 'A dish'} is no longer available. Update your cart and try again.",
                409,
            )

        unit_price = int(dish.price_paise)
        addons_unit = 0
        oi_addons: list[OrderItemAddon] = []
        for link in ci.selected_addons:
            addon = link.addon
            if addon is None or not addon.is_available:
                raise OrderError(f"An add-on for {dish.name} is no longer available.", 409)
            addons_unit += int(addon.price_paise)
            oi_addons.append(
                OrderItemAddon(
                    addon_id=addon.id,
                    group_name=addon.group.name if addon.group else "",
                    addon_name=addon.name,
                    price_paise=int(addon.price_paise),
                )
            )

        line_base = unit_price * ci.quantity
        line_addons = addons_unit * ci.quantity
        subtotal_paise += line_base
        addons_paise += line_addons

        oi = OrderItem(
            dish_id=dish.id,
            dish_name=dish.name,
            is_veg=dish.is_veg,
            unit_price_paise=unit_price,
            addons_unit_paise=addons_unit,
            quantity=ci.quantity,
            line_total_paise=line_base + line_addons,
        )
        oi.addons = oi_addons
        order_items.append(oi)

    food_total = subtotal_paise + addons_paise
    if food_total < restaurant.min_order_paise:
        raise OrderError(
            f"Minimum order for {restaurant.name} is {restaurant.to_dict()['min_order_display']}.",
            400,
        )

    coupon_obj = None
    coupon_code_override = clean_text(payload.get("coupon_code", ""), 40)
    if coupon_code_override:
        try:
            coupon_obj = pricing_service.validate_coupon(coupon_code_override, restaurant.id, food_total)
        except pricing_service.PricingError as err:
            raise OrderError(err.message, err.status_code, {"coupon_code": err.message})
    elif cart.coupon_id:
        coupon_obj = db.session.get(Coupon, cart.coupon_id)

    totals = pricing_service.calculate_totals(subtotal_paise, addons_paise, restaurant, coupon_obj)
    applied_coupon = totals["applied_coupon"]
    if applied_coupon is not None:
        applied_coupon.used_count = int(applied_coupon.used_count or 0) + 1

    order = Order(
        order_number=_generate_order_number(),
        idempotency_key=idem_key or None,
        user_id=user.id,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        address_id=address.id,
        recipient_name=address.recipient_name,
        phone=address.phone,
        delivery_address=address.formatted(),
        coupon_code=applied_coupon.code if applied_coupon else "",
        payment_method=payment_method,
        payment_status="pending",
        status="placed",
        notes=notes,
        subtotal_paise=totals["subtotal_paise"],
        addons_paise=totals["addons_paise"],
        discount_paise=totals["discount_paise"],
        delivery_fee_paise=totals["delivery_fee_paise"],
        tax_paise=totals["tax_paise"],
        total_paise=totals["total_paise"],
        estimated_minutes=restaurant.delivery_time_mins,
        rider_pin=_generate_rider_pin(),
    )
    order.items = order_items
    db.session.add(order)
    db.session.flush()

    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=None,
            to_status="placed",
            changed_by_user_id=user.id,
            note="Order placed by customer.",
        )
    )

    if payment_method == "cod":
        db.session.add(
            Payment(
                order_id=order.id,
                idempotency_key=f"cod-{order.order_number}",
                method="cod",
                amount_paise=order.total_paise,
                status="pending",
                provider_ref="COD",
                is_simulation=True,
            )
        )

    CartItem.query.filter_by(cart_id=cart.id).delete()
    cart.restaurant_id = None
    cart.coupon_id = None
    db.session.commit()
    return order


def get_customer_order(user: User, order_id: int) -> Order:
    order = Order.query.filter_by(id=order_id, user_id=user.id).first()
    if order is None:
        raise OrderError("Order not found.", 404)
    return order


def list_customer_orders(user: User, page: int = 1, per_page: int = 10) -> dict:
    pagination = (
        Order.query.filter_by(user_id=user.id)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .paginate(page=max(1, page), per_page=max(1, min(per_page, 50)), error_out=False)
    )
    return {
        "orders": [o.to_dict(include_history=False) for o in pagination.items],
        "pagination": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
        },
    }


def transition_order_status(order: Order, new_status: str, actor: User, note: str = "") -> Order:
    target = clean_text(new_status, 30).lower()
    allowed = VALID_TRANSITIONS.get(order.status, set())
    if target not in allowed:
        raise OrderError(f"Cannot move order from '{order.status}' to '{target}'.", 400)

    prev = order.status
    order.status = target
    if target == "delivered" and order.payment_method == "cod":
        order.payment_status = "paid"
        cod_pay = Payment.query.filter_by(order_id=order.id, method="cod").first()
        if cod_pay:
            cod_pay.status = "succeeded"
    if target == "cancelled" and order.payment_status == "paid":
        order.payment_status = "refunded"

    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=prev,
            to_status=target,
            changed_by_user_id=actor.id,
            note=clean_text(note, 240) or f"Status updated to {target.replace('_', ' ')}.",
        )
    )
    db.session.commit()
    try:
        from app.realtime import emit_order_status_update
        emit_order_status_update(order)
    except Exception:
        pass
    return order


def cancel_customer_order(user: User, order_id: int, reason: str = "") -> Order:
    order = get_customer_order(user, order_id)
    if order.status not in CUSTOMER_CANCELLABLE:
        raise OrderError("This order can no longer be cancelled.", 400)
    return transition_order_status(
        order,
        "cancelled",
        actor=user,
        note=reason or "Cancelled by customer.",
    )


def reorder_to_cart(user: User, order_id: int, replace_cart: bool = False) -> dict:
    order = get_customer_order(user, order_id)
    available_pairs = []
    skipped = []
    for oi in order.items:
        dish = db.session.get(Dish, oi.dish_id) if oi.dish_id else None
        if dish and dish.is_available and dish.restaurant and dish.restaurant.is_active and dish.restaurant.is_open:
            addon_ids = [
                a.addon_id for a in oi.addons if a.addon_id is not None
            ]
            available_pairs.append((dish, oi.quantity, addon_ids))
        else:
            skipped.append(oi.dish_name)

    if not available_pairs:
        raise OrderError("None of the dishes from this order are currently available.", 409)

    cart = cart_service.get_or_create_cart(user)
    first_rest_id = available_pairs[0][0].restaurant_id
    if cart.items and cart.restaurant_id and cart.restaurant_id != first_rest_id and not replace_cart:
        raise OrderError(
            "Your cart has dishes from another restaurant. Clear your cart to reorder?",
            409,
        )
    if replace_cart:
        cart_service.clear_cart(user)

    last_cart = None
    for dish, qty, addon_ids in available_pairs:
        try:
            last_cart = cart_service.add_item(
                user,
                dish.id,
                qty,
                addon_ids_raw=addon_ids,
                replace_cart=False,
            )
        except cart_service.CartError:
            last_cart = cart_service.add_item(
                user,
                dish.id,
                qty,
                addon_ids_raw=[],
                replace_cart=False,
            )
    return {
        "cart": last_cart or cart_service.build_cart_payload(user),
        "skipped": skipped,
    }


def submit_order_rating(user: User, order_id: int, score_raw, comment_raw: str = "") -> Rating:
    order = get_customer_order(user, order_id)
    if order.status != "delivered":
        raise OrderError("You can rate an order only after it is delivered.", 400)
    if order.rating is not None:
        raise OrderError("You have already rated this order.", 409)
    if not order.restaurant_id:
        raise OrderError("Restaurant is no longer available for rating.", 400)

    score = parse_int(score_raw, 1, 5)
    if score is None:
        raise OrderError("Select a rating between 1 and 5.", 400, {"score": "Choose 1 to 5 stars."})

    rating = Rating(
        user_id=user.id,
        restaurant_id=order.restaurant_id,
        order_id=order.id,
        score=score,
        comment=clean_multiline(comment_raw, 500),
    )
    db.session.add(rating)
    db.session.commit()
    restaurant_service.recompute_restaurant_rating(order.restaurant_id)
    return rating
