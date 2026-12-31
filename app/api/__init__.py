import secrets
from flask import Blueprint, current_app, request, session
from flask_login import current_user, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash
from app.extensions import db, limiter
from app.models import (
    Address,
    CustomerProfile,
    Dish,
    Favourite,
    Order,
    Restaurant,
    SupportTicket,
    User,
)
from app.services import (
    cart_service,
    geo_service,
    order_service,
    owner_service,
    payment_service,
    pricing_service,
    restaurant_service,
)
from app.realtime import (
    emit_rider_location,
    get_order_geo_context,
    start_route_simulation,
    user_can_access_order,
    user_can_push_rider_location,
)
from app.utils.formatting import utcnow
from app.utils.decorators import login_required_json, owner_required_json
from app.utils.formatting import (
    api_error,
    api_ok,
    clean_multiline,
    clean_text,
    parse_int,
    validate_email,
    validate_phone,
    validate_pincode,
)

bp = Blueprint("api", __name__, url_prefix="/api")


# --- Auth ---
@bp.post("/auth/register")
@limiter.limit("20 per minute")
def api_register():
    payload = request.get_json(silent=True) or {}
    errors = {}
    name = clean_text(payload.get("name"), 120)
    email, email_err = validate_email(payload.get("email"))
    password = payload.get("password") or ""
    confirm = payload.get("confirm_password", password)
    if len(name) < 2:
        errors["name"] = "Enter your full name."
    if email_err:
        errors["email"] = email_err
    if not isinstance(password, str) or len(password) < 8:
        errors["password"] = "Password must be at least 8 characters."
    if password != confirm:
        errors["confirm_password"] = "Passwords do not match."
    phone = None
    raw_phone = payload.get("phone")
    if isinstance(raw_phone, str) and raw_phone.strip():
        phone, phone_err = validate_phone(raw_phone)
        if phone_err:
            errors["phone"] = phone_err
    if errors:
        return api_error("Please fix the highlighted fields.", 400, errors)
    if User.query.filter_by(email=email).first():
        return api_error("An account with this email already exists.", 409, {"email": "Email already registered."})

    # Always force customer role on public registration.
    user = User(
        name=name,
        email=email,
        phone=phone,
        password_hash=generate_password_hash(password),
        role="customer",
    )
    user.profile = CustomerProfile()
    db.session.add(user)
    db.session.commit()
    login_user(user)
    return api_ok({"user": user.to_dict()}, "Account created successfully.", 201)


@bp.post("/auth/login")
@limiter.limit("12 per minute")
def api_login():
    payload = request.get_json(silent=True) or {}
    email, email_err = validate_email(payload.get("email"))
    password = payload.get("password") or ""
    if email_err or not password:
        return api_error("Enter your email and password.", 400)
    user = User.query.filter_by(email=email).first()
    if user is None or not check_password_hash(user.password_hash, password):
        return api_error("Email or password is incorrect.", 401)
    if not user.is_active:
        return api_error("This account is deactivated.", 403)
    login_user(user, remember=bool(payload.get("remember")))
    return api_ok({"user": user.to_dict()}, "Signed in successfully.")


@bp.post("/auth/logout")
def api_logout():
    logout_user()
    return api_ok({}, "Signed out successfully.")


# --- Restaurants & Search ---
@bp.get("/restaurants")
def api_restaurants():
    page = request.args.get("page", 1, type=int) or 1
    per_page = request.args.get("per_page", 12, type=int) or 12
    data = restaurant_service.query_restaurants(request.args, user=current_user, page=page, per_page=per_page)
    return api_ok(data)


@bp.get("/restaurants/<int:restaurant_id>")
def api_restaurant_detail(restaurant_id: int):
    restaurant = Restaurant.query.filter_by(id=restaurant_id, is_active=True).first()
    if restaurant is None:
        return api_error("Restaurant not found.", 404)
    fav = False
    if current_user.is_authenticated:
        fav = Favourite.query.filter_by(user_id=current_user.id, restaurant_id=restaurant.id).first() is not None
    return api_ok({"restaurant": restaurant.to_dict(is_favourited=fav)})


@bp.get("/restaurants/<int:restaurant_id>/menu")
def api_restaurant_menu(restaurant_id: int):
    restaurant = Restaurant.query.filter_by(id=restaurant_id, is_active=True).first()
    if restaurant is None:
        return api_error("Restaurant not found.", 404)
    sections = restaurant_service.get_restaurant_menu_payload(
        restaurant,
        diet=request.args.get("diet", "all"),
        q=request.args.get("q", ""),
    )
    return api_ok({"restaurant": restaurant.to_dict(), "sections": sections})


@bp.get("/dishes/<int:dish_id>")
def api_dish_detail(dish_id: int):
    dish = Dish.query.get(dish_id)
    if dish is None or not dish.restaurant or not dish.restaurant.is_active:
        return api_error("Dish not found.", 404)
    return api_ok({"dish": dish.to_dict(include_addons=True)})


@bp.get("/search")
def api_search():
    page = request.args.get("page", 1, type=int) or 1
    data = restaurant_service.search_catalog(request.args, user=current_user, page=page, per_page=12)
    return api_ok(data)


# --- Cart ---
@bp.get("/cart")
@login_required_json
def api_get_cart():
    return api_ok({"cart": cart_service.build_cart_payload(current_user)})


@bp.post("/cart/items")
@login_required_json
def api_add_cart_item():
    payload = request.get_json(silent=True) or {}
    try:
        cart = cart_service.add_item(
            current_user,
            payload.get("dish_id"),
            payload.get("quantity", 1),
            addon_ids_raw=payload.get("addon_ids", []),
            special_instructions=payload.get("special_instructions", ""),
            replace_cart=bool(payload.get("replace_cart", False)),
        )
    except cart_service.CartError as err:
        return api_error(err.message, err.status_code, code=err.code, data=err.data)
    return api_ok({"cart": cart}, "Item added to cart.")


@bp.patch("/cart/items/<int:item_id>")
@login_required_json
def api_update_cart_item(item_id: int):
    payload = request.get_json(silent=True) or {}
    if "quantity" not in payload:
        return api_error("Provide a quantity.", 400)
    try:
        cart = cart_service.update_item_quantity(
            current_user,
            item_id,
            payload.get("quantity"),
            addon_ids_raw=payload.get("addon_ids"),
        )
    except cart_service.CartError as err:
        return api_error(err.message, err.status_code)
    return api_ok({"cart": cart}, "Cart updated.")


@bp.delete("/cart/items/<int:item_id>")
@login_required_json
def api_delete_cart_item(item_id: int):
    try:
        cart = cart_service.remove_item(current_user, item_id)
    except cart_service.CartError as err:
        return api_error(err.message, err.status_code)
    return api_ok({"cart": cart}, "Item removed.")


@bp.delete("/cart")
@login_required_json
def api_clear_cart():
    return api_ok({"cart": cart_service.clear_cart(current_user)}, "Cart cleared.")


# --- Coupons ---
@bp.post("/coupons/validate")
@login_required_json
def api_validate_coupon():
    payload = request.get_json(silent=True) or {}
    code = clean_text(payload.get("code", ""), 40)
    apply_flag = bool(payload.get("apply", False))
    try:
        if apply_flag:
            cart = cart_service.apply_coupon(current_user, code)
            return api_ok({"cart": cart, "coupon": cart["coupon"]}, f"Coupon {code.upper()} applied.")
        cart = cart_service.build_cart_payload(current_user)
        food_total = cart["subtotal_paise"] + cart["addons_paise"]
        rest_id = cart["restaurant"]["id"] if cart["restaurant"] else None
        coupon = pricing_service.validate_coupon(code, rest_id, food_total)
        discount = pricing_service.compute_discount_paise(coupon, food_total)
        return api_ok({"coupon": coupon.to_dict(), "discount_paise": discount}, "Coupon is valid.")
    except (pricing_service.PricingError, cart_service.CartError) as err:
        return api_error(err.message, err.status_code)


@bp.delete("/coupons")
@login_required_json
def api_remove_coupon():
    return api_ok({"cart": cart_service.remove_coupon(current_user)}, "Coupon removed.")


# --- Addresses ---
@bp.get("/addresses")
@login_required_json
def api_list_addresses():
    rows = Address.query.filter_by(user_id=current_user.id).order_by(Address.is_default.desc(), Address.updated_at.desc()).all()
    return api_ok({"addresses": [a.to_dict() for a in rows]})


@bp.post("/addresses")
@login_required_json
def api_create_address():
    payload = request.get_json(silent=True) or {}
    errors = {}
    recipient = clean_text(payload.get("recipient_name"), 120)
    phone, phone_err = validate_phone(payload.get("phone"))
    line1 = clean_text(payload.get("line1"), 255)
    pincode, pin_err = validate_pincode(payload.get("pincode"))
    if len(recipient) < 2:
        errors["recipient_name"] = "Enter the recipient name."
    if phone_err:
        errors["phone"] = phone_err
    if len(line1) < 5:
        errors["line1"] = "Enter house number and street."
    if pin_err:
        errors["pincode"] = pin_err
    if errors:
        return api_error("Fix address errors.", 400, errors)

    is_default = bool(payload.get("is_default")) or Address.query.filter_by(user_id=current_user.id).count() == 0
    if is_default:
        Address.query.filter_by(user_id=current_user.id).update({"is_default": False})
    lat_val, lng_val = None, None
    if payload.get("latitude") not in (None, "") and payload.get("longitude") not in (None, ""):
        coords, coord_err = geo_service.validate_coords(payload.get("latitude"), payload.get("longitude"))
        if coord_err:
            return api_error(coord_err, 400)
        lat_val, lng_val = coords
    addr = Address(
        user_id=current_user.id,
        label=clean_text(payload.get("label", "Home"), 40) or "Home",
        recipient_name=recipient,
        phone=phone,
        line1=line1,
        line2=clean_text(payload.get("line2", ""), 255),
        landmark=clean_text(payload.get("landmark", ""), 160),
        city=clean_text(payload.get("city", "Bengaluru"), 80) or "Bengaluru",
        pincode=pincode,
        latitude=lat_val,
        longitude=lng_val,
        is_default=is_default,
    )
    db.session.add(addr)
    db.session.commit()
    return api_ok({"address": addr.to_dict()}, "Address saved.", 201)


@bp.patch("/addresses/<int:address_id>")
@login_required_json
def api_update_address(address_id: int):
    addr = Address.query.filter_by(id=address_id, user_id=current_user.id).first()
    if addr is None:
        return api_error("Address not found.", 404)
    payload = request.get_json(silent=True) or {}
    if "label" in payload:
        addr.label = clean_text(payload.get("label"), 40) or addr.label
    if "recipient_name" in payload:
        val = clean_text(payload.get("recipient_name"), 120)
        if len(val) < 2:
            return api_error("Enter a valid recipient name.", 400)
        addr.recipient_name = val
    if "phone" in payload:
        ph, err = validate_phone(payload.get("phone"))
        if err:
            return api_error(err, 400)
        addr.phone = ph
    if "line1" in payload:
        val = clean_text(payload.get("line1"), 255)
        if len(val) < 5:
            return api_error("Enter house number and street.", 400)
        addr.line1 = val
    if "line2" in payload:
        addr.line2 = clean_text(payload.get("line2"), 255)
    if "landmark" in payload:
        addr.landmark = clean_text(payload.get("landmark"), 160)
    if "city" in payload:
        addr.city = clean_text(payload.get("city"), 80) or addr.city
    if "pincode" in payload:
        pin, err = validate_pincode(payload.get("pincode"))
        if err:
            return api_error(err, 400)
        addr.pincode = pin
    if payload.get("is_default"):
        Address.query.filter_by(user_id=current_user.id).update({"is_default": False})
        addr.is_default = True
    db.session.commit()
    return api_ok({"address": addr.to_dict()}, "Address updated.")


@bp.delete("/addresses/<int:address_id>")
@login_required_json
def api_delete_address(address_id: int):
    addr = Address.query.filter_by(id=address_id, user_id=current_user.id).first()
    if addr is None:
        return api_error("Address not found.", 404)
    was_default = addr.is_default
    db.session.delete(addr)
    db.session.flush()
    if was_default:
        nxt = Address.query.filter_by(user_id=current_user.id).order_by(Address.updated_at.desc()).first()
        if nxt:
            nxt.is_default = True
    db.session.commit()
    return api_ok({}, "Address deleted.")


# --- Orders & Payments ---
@bp.post("/orders")
@login_required_json
def api_create_order():
    payload = request.get_json(silent=True) or {}
    try:
        order = order_service.create_order_from_cart(current_user, payload)
    except order_service.OrderError as err:
        return api_error(err.message, err.status_code, err.fields)
    return api_ok(
        {
            "order": order.to_dict(include_history=True),
            "redirect_url": (
                f"/payment/mock/{order.id}"
                if order.payment_method == "mock_online" and order.payment_status != "paid"
                else f"/orders/success/{order.id}"
            ),
        },
        "Order placed successfully.",
        201,
    )


@bp.get("/orders")
@login_required_json
def api_list_orders():
    page = request.args.get("page", 1, type=int) or 1
    data = order_service.list_customer_orders(current_user, page=page, per_page=10)
    return api_ok(data)


@bp.get("/orders/<int:order_id>")
def api_order_detail(order_id: int):
    order = db.session.get(Order, order_id)
    if order is None or not user_can_access_order(current_user, order):
        return api_error("Order not found.", 404)
    data = order.to_dict(include_history=True)
    data["geo"] = get_order_geo_context(order)
    return api_ok({"order": data})


@bp.get("/orders/<int:order_id>/route")
def api_order_route(order_id: int):
    order = db.session.get(Order, order_id)
    if order is None or not user_can_access_order(current_user, order):
        return api_error("Order not found.", 404)
    geo = get_order_geo_context(order)
    start = (
        (geo["rider"]["lat"], geo["rider"]["lng"])
        if geo["rider"]
        else (geo["restaurant"]["lat"], geo["restaurant"]["lng"])
    )
    end = (geo["destination"]["lat"], geo["destination"]["lng"])
    route = geo_service.get_route_with_fallback(
        start, end, current_app.config.get("OLA_MAPS_API_KEY", "")
    )
    return api_ok({"route": route})


@bp.post("/orders/<int:order_id>/rider/location")
def api_push_rider_location(order_id: int):
    order = db.session.get(Order, order_id)
    if order is None or not user_can_push_rider_location(current_user, order):
        return api_error("Order not found or access denied.", 404)
    payload = request.get_json(silent=True) or {}
    coords, coord_err = geo_service.validate_coords(payload.get("lat"), payload.get("lng"))
    if coord_err:
        return api_error(coord_err, 400)
    lat, lng = coords
    if order.rider_lat is not None and order.rider_lng is not None:
        order.rider_heading = geo_service.compute_bearing(order.rider_lat, order.rider_lng, lat, lng)
    order.rider_lat = lat
    order.rider_lng = lng
    order.rider_updated_at = utcnow()
    db.session.commit()
    emit_rider_location(order)
    return api_ok({"geo": get_order_geo_context(order)}, "Live location updated.")


@bp.post("/orders/<int:order_id>/rider/simulate")
def api_simulate_rider_location(order_id: int):
    order = db.session.get(Order, order_id)
    if order is None or not user_can_access_order(current_user, order):
        return api_error("Order not found.", 404)
    if order.status == "cancelled":
        return api_error("Cannot simulate delivery on a cancelled order.", 400)
    started = start_route_simulation(order.id)
    return api_ok(
        {"started": started, "order_id": order.id},
        "Simulated rider dispatch started." if started else "Simulation already running for this order.",
    )


@bp.post("/orders/<int:order_id>/cancel")
@login_required_json
def api_cancel_order(order_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        order = order_service.cancel_customer_order(
            current_user, order_id, reason=payload.get("reason", "")
        )
    except order_service.OrderError as err:
        return api_error(err.message, err.status_code)
    return api_ok({"order": order.to_dict(include_history=True)}, "Order cancelled.")


@bp.post("/orders/<int:order_id>/reorder")
@login_required_json
def api_reorder(order_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        result = order_service.reorder_to_cart(
            current_user, order_id, replace_cart=bool(payload.get("replace_cart", False))
        )
    except order_service.OrderError as err:
        return api_error(err.message, err.status_code)
    return api_ok(result, "Items added to your cart.")


@bp.post("/orders/<int:order_id>/rating")
@login_required_json
def api_rate_order(order_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        rating = order_service.submit_order_rating(
            current_user,
            order_id,
            payload.get("score"),
            payload.get("comment", ""),
        )
    except order_service.OrderError as err:
        return api_error(err.message, err.status_code, err.fields)
    return api_ok({"rating": rating.to_dict()}, "Thank you for your rating.", 201)


@bp.post("/payments/mock")
@login_required_json
def api_mock_payment():
    payload = request.get_json(silent=True) or {}
    order_id = parse_int(payload.get("order_id"), 1, 10**9)
    if order_id is None:
        return api_error("Invalid order ID.", 400)
    try:
        payment = payment_service.process_mock_payment(
            current_user,
            order_id,
            payload.get("outcome", "success"),
            payload.get("idempotency_key", ""),
        )
    except payment_service.PaymentError as err:
        return api_error(err.message, err.status_code)
    return api_ok(
        {
            "payment": payment.to_dict(),
            "redirect_url": f"/orders/success/{order_id}" if payment.status == "succeeded" else None,
        },
        "Payment processed (simulation)." if payment.status == "succeeded" else "Simulated payment failed.",
    )


# --- Favourites ---
@bp.get("/favourites")
@login_required_json
def api_favourites():
    favs = Favourite.query.filter_by(user_id=current_user.id).order_by(Favourite.created_at.desc()).all()
    return api_ok({"restaurants": [f.restaurant.to_dict(is_favourited=True) for f in favs if f.restaurant]})


@bp.post("/favourites/<int:restaurant_id>")
@login_required_json
def api_add_favourite(restaurant_id: int):
    restaurant = Restaurant.query.filter_by(id=restaurant_id, is_active=True).first()
    if restaurant is None:
        return api_error("Restaurant not found.", 404)
    existing = Favourite.query.filter_by(user_id=current_user.id, restaurant_id=restaurant.id).first()
    if existing is None:
        db.session.add(Favourite(user_id=current_user.id, restaurant_id=restaurant.id))
        db.session.commit()
    return api_ok({"restaurant_id": restaurant.id, "is_favourited": True}, "Added to favourites.")


@bp.delete("/favourites/<int:restaurant_id>")
@login_required_json
def api_remove_favourite(restaurant_id: int):
    fav = Favourite.query.filter_by(user_id=current_user.id, restaurant_id=restaurant_id).first()
    if fav:
        db.session.delete(fav)
        db.session.commit()
    return api_ok({"restaurant_id": restaurant_id, "is_favourited": False}, "Removed from favourites.")


# --- Support Tickets ---
@bp.post("/support/tickets")
@login_required_json
def api_create_ticket():
    payload = request.get_json(silent=True) or {}
    subject = clean_text(payload.get("subject"), 160)
    message = clean_multiline(payload.get("message"), 1000)
    if len(subject) < 4 or len(message) < 10:
        return api_error("Enter a subject and detailed message.", 400)
    ticket = SupportTicket(
        ticket_number=f"TK-{secrets.token_hex(3).upper()}",
        user_id=current_user.id,
        order_id=parse_int(payload.get("order_id"), 1, 10**9),
        subject=subject,
        category=clean_text(payload.get("category", "order"), 40),
        message=message,
        status="open",
    )
    db.session.add(ticket)
    db.session.commit()
    return api_ok({"ticket": ticket.to_dict()}, "Support ticket created.", 201)


# --- Owner REST APIs ---
@bp.get("/owner/dashboard")
@owner_required_json
def api_owner_dashboard():
    try:
        restaurant = owner_service.require_owner_restaurant(current_user)
    except owner_service.OwnerError as err:
        return api_error(err.message, err.status_code)
    return api_ok(owner_service.get_dashboard_metrics(restaurant))


@bp.get("/owner/orders")
@owner_required_json
def api_owner_orders():
    try:
        restaurant = owner_service.require_owner_restaurant(current_user)
    except owner_service.OwnerError as err:
        return api_error(err.message, err.status_code)
    status_filter = request.args.get("status", "all").strip().lower()
    q = Order.query.filter_by(restaurant_id=restaurant.id)
    if status_filter and status_filter != "all":
        q = q.filter_by(status=status_filter)
    orders = q.order_by(Order.created_at.desc(), Order.id.desc()).all()
    return api_ok({"orders": [o.to_dict(include_history=True) for o in orders]})


@bp.patch("/owner/orders/<int:order_id>/status")
@owner_required_json
def api_owner_update_status(order_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        restaurant = owner_service.require_owner_restaurant(current_user)
        order = owner_service.update_owner_order_status(
            current_user,
            restaurant,
            order_id,
            payload.get("status", ""),
            note=payload.get("note", ""),
        )
    except owner_service.OwnerError as err:
        return api_error(err.message, err.status_code)
    return api_ok({"order": order.to_dict(include_history=True)}, "Order status updated.")


@bp.post("/owner/dishes")
@owner_required_json
def api_owner_create_dish():
    payload = request.get_json(silent=True) or {}
    try:
        restaurant = owner_service.require_owner_restaurant(current_user)
        dish = owner_service.create_dish(restaurant, payload)
    except owner_service.OwnerError as err:
        return api_error(err.message, err.status_code, err.fields)
    return api_ok({"dish": dish.to_dict()}, "Dish created.", 201)


@bp.patch("/owner/dishes/<int:dish_id>")
@owner_required_json
def api_owner_update_dish(dish_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        restaurant = owner_service.require_owner_restaurant(current_user)
        dish = owner_service.update_dish(restaurant, dish_id, payload)
    except owner_service.OwnerError as err:
        return api_error(err.message, err.status_code, err.fields)
    return api_ok({"dish": dish.to_dict()}, "Dish updated.")


@bp.delete("/owner/dishes/<int:dish_id>")
@owner_required_json
def api_owner_delete_dish(dish_id: int):
    try:
        restaurant = owner_service.require_owner_restaurant(current_user)
        owner_service.delete_dish(restaurant, dish_id)
    except owner_service.OwnerError as err:
        return api_error(err.message, err.status_code)
    return api_ok({}, "Dish deleted.")


# --- Location Picker & Ola Maps Geocoding ---
@bp.get("/location/autocomplete")
def api_location_autocomplete():
    q = clean_text(request.args.get("q", ""), 120)
    results = geo_service.ola_autocomplete(q, current_app.config.get("OLA_MAPS_API_KEY", ""))
    return api_ok({"predictions": results})


@bp.get("/location/details")
def api_location_details():
    place_id = clean_text(request.args.get("place_id", ""), 200)
    if not place_id:
        return api_error("Missing place_id.", 400)
    details = geo_service.ola_place_details(place_id, current_app.config.get("OLA_MAPS_API_KEY", ""))
    if details is None:
        return api_error("Could not fetch place details.", 404)
    return api_ok({"place": details})


@bp.get("/location/reverse")
def api_location_reverse():
    coords, coord_err = geo_service.validate_coords(request.args.get("lat"), request.args.get("lng"))
    if coord_err:
        return api_error(coord_err, 400)
    place = geo_service.ola_reverse_geocode(
        coords[0], coords[1], current_app.config.get("OLA_MAPS_API_KEY", "")
    )
    return api_ok({"place": place})


@bp.post("/location/select")
def api_location_select():
    payload = request.get_json(silent=True) or {}
    label = clean_text(payload.get("label", ""), 60)
    city = clean_text(payload.get("city", ""), 80) or current_app.config["DEFAULT_CITY"]
    area = clean_text(payload.get("area", ""), 120)
    formatted = clean_text(payload.get("formatted_address", ""), 260) or label or city
    lat_val, lng_val = 12.9716, 77.5946
    if payload.get("lat") not in (None, "") and payload.get("lng") not in (None, ""):
        coords, coord_err = geo_service.validate_coords(payload.get("lat"), payload.get("lng"))
        if coord_err:
            return api_error(coord_err, 400)
        lat_val, lng_val = coords
    short_label = (label or area or city)[:28]
    loc = {
        "label": short_label,
        "city": city,
        "area": area,
        "formatted_address": formatted,
        "lat": lat_val,
        "lng": lng_val,
    }
    session["selected_location"] = loc
    session.modified = True
    return api_ok({"location": loc}, f"Delivery location set to {short_label}.")
