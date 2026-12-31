import secrets
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required
from app.extensions import db
from app.models import (
    Address,
    Coupon,
    CustomerProfile,
    Dish,
    Favourite,
    Order,
    Restaurant,
    SupportTicket,
)
from app.services import restaurant_service
from app.utils.formatting import clean_multiline, clean_text, validate_phone, validate_pincode

bp = Blueprint("customer", __name__)


ONBOARDING_STEPS = {
    1: {
        "step": 1,
        "title": "100+ neighbourhood kitchens, one table.",
        "body": "Browse tandoor grills, coastal curries, crisp dosas, wok noodles, wood-fired pizzas, and late-night desserts across Bengaluru.",
        "image": "/static/images/dishes/butter-chicken.jpg",
        "cta": "Next",
        "next_url": "/onboarding/2",
    },
    2: {
        "step": 2,
        "title": "Customize every plate your way.",
        "body": "Pick spice levels, extra bread, chutneys, and add-ons right inside each dish view — with exact ₹ totals calculated on the server.",
        "image": "/static/images/dishes/masala-dosa.jpg",
        "cta": "Next",
        "next_url": "/onboarding/3",
    },
    3: {
        "step": 3,
        "title": "Clear pricing from bag to doorstep.",
        "body": "Apply live coupons, pay with Cash on Delivery or simulated online checkout, and follow every kitchen status update live.",
        "image": "/static/images/dishes/hyderabadi-chicken-biryani.jpg",
        "cta": "Start Ordering",
        "next_url": "/home",
    },
}


@bp.get("/")
def splash():
    total_restaurants = Restaurant.query.filter_by(is_active=True).count()
    total_dishes = Dish.query.filter_by(is_available=True).count()
    return render_template(
        "customer/splash.html",
        total_restaurants=total_restaurants,
        total_dishes=total_dishes,
    )


@bp.get("/onboarding/<int:step>")
def onboarding(step: int):
    data = ONBOARDING_STEPS.get(step)
    if data is None:
        abort(404)
    return render_template("customer/onboarding.html", slide=data, total_steps=3)


@bp.get("/home")
def home():
    cuisines = restaurant_service.list_cuisines()
    sel_loc = session.get("selected_location") or {}
    sel_city = (sel_loc.get("city") or "").strip()
    city_filter = ""
    if sel_city and Restaurant.query.filter(Restaurant.is_active.is_(True), Restaurant.city.ilike(sel_city)).first():
        city_filter = sel_city

    featured_data = restaurant_service.query_restaurants({"sort": "popular", "city": city_filter}, user=current_user, page=1, per_page=8)
    top_rated = restaurant_service.query_restaurants({"sort": "rating", "city": city_filter}, user=current_user, page=1, per_page=4)
    picks_query = (
        Dish.query.join(Restaurant)
        .filter(Dish.is_available.is_(True), Dish.is_bestseller.is_(True), Restaurant.is_active.is_(True))
    )
    if city_filter:
        picks_query = picks_query.filter(Restaurant.city.ilike(city_filter))
    quick_picks = picks_query.order_by(Dish.id).limit(8).all()
    if not quick_picks:
        quick_picks = (
            Dish.query.join(Restaurant)
            .filter(Dish.is_available.is_(True), Dish.is_bestseller.is_(True), Restaurant.is_active.is_(True))
            .order_by(Dish.id)
            .limit(8)
            .all()
        )
    active_coupons = Coupon.query.filter_by(is_active=True).order_by(Coupon.id).limit(4).all()
    recent_orders = []
    if current_user.is_authenticated:
        recent_orders = (
            Order.query.filter_by(user_id=current_user.id)
            .order_by(Order.created_at.desc())
            .limit(3)
            .all()
        )
    cuisine_chips = [
        {"label": "North Indian", "img": "/static/images/dishes/butter-chicken.jpg"},
        {"label": "Biryani", "img": "/static/images/dishes/hyderabadi-chicken-biryani.jpg"},
        {"label": "South Indian", "img": "/static/images/dishes/masala-dosa.jpg"},
        {"label": "Chinese", "img": "/static/images/dishes/manchurian.jpg"},
        {"label": "Italian", "img": "/static/images/dishes/margherita-pizza.jpg"},
        {"label": "Burgers", "img": "/static/images/dishes/smash-burger.jpg"},
        {"label": "Street Food", "img": "/static/images/dishes/pani-puri.jpg"},
        {"label": "Desserts", "img": "/static/images/dishes/chocolate-brownie.jpg"},
    ]
    if city_filter:
        total_restaurants = Restaurant.query.filter(Restaurant.is_active.is_(True), Restaurant.city.ilike(city_filter)).count()
        total_dishes = (
            Dish.query.join(Restaurant)
            .filter(Dish.is_available.is_(True), Restaurant.is_active.is_(True), Restaurant.city.ilike(city_filter))
            .count()
        )
    else:
        total_restaurants = Restaurant.query.filter_by(is_active=True).count()
        total_dishes = Dish.query.filter_by(is_available=True).count()
    return render_template(
        "customer/home.html",
        cuisines=cuisines,
        cuisine_chips=cuisine_chips,
        featured_restaurants=featured_data["restaurants"],
        top_rated_restaurants=top_rated["restaurants"],
        quick_picks=[d.to_dict() for d in quick_picks],
        coupons=[c.to_dict() for c in active_coupons],
        recent_orders=recent_orders,
        total_restaurants=total_restaurants,
        total_dishes=total_dishes,
    )


@bp.get("/search")
def search_page():
    q = clean_text(request.args.get("q", ""), 100)
    diet = clean_text(request.args.get("diet", "all"), 20).lower()
    cuisine = clean_text(request.args.get("cuisine", ""), 60)
    sort = clean_text(request.args.get("sort", "popular"), 30)
    page = request.args.get("page", 1, type=int) or 1
    results = restaurant_service.search_catalog(
        {"q": q, "diet": diet, "cuisine": cuisine, "sort": sort},
        user=current_user,
        page=page,
        per_page=12,
    )
    return render_template(
        "customer/search.html",
        query=q,
        diet=diet,
        cuisine=cuisine,
        sort=sort,
        cuisines=restaurant_service.list_cuisines(),
        restaurants=results["restaurants"],
        dishes=results["dishes"],
        pagination=results["pagination"],
    )


@bp.get("/offers")
def offers_page():
    coupons = Coupon.query.filter_by(is_active=True).order_by(Coupon.min_order_paise.asc(), Coupon.id).all()
    return render_template("customer/offers.html", coupons=[c.to_dict() for c in coupons])


@bp.get("/favourites")
@login_required
def favourites_page():
    favs = (
        Favourite.query.filter_by(user_id=current_user.id)
        .join(Restaurant)
        .filter(Restaurant.is_active.is_(True))
        .order_by(Favourite.created_at.desc())
        .all()
    )
    restaurants = [f.restaurant.to_dict(is_favourited=True) for f in favs]
    return render_template("customer/favourites.html", restaurants=restaurants)


@bp.route("/addresses", methods=["GET", "POST"])
@login_required
def addresses_page():
    errors = {}
    if request.method == "POST":
        action = request.form.get("action", "create")
        if action == "delete":
            addr_id = request.form.get("address_id", type=int)
            addr = Address.query.filter_by(id=addr_id, user_id=current_user.id).first()
            if addr:
                was_default = addr.is_default
                db.session.delete(addr)
                db.session.flush()
                if was_default:
                    nxt = Address.query.filter_by(user_id=current_user.id).order_by(Address.updated_at.desc()).first()
                    if nxt:
                        nxt.is_default = True
                db.session.commit()
                flash("Address removed.", "success")
            return redirect(url_for("customer.addresses_page"))
        elif action == "default":
            addr_id = request.form.get("address_id", type=int)
            addr = Address.query.filter_by(id=addr_id, user_id=current_user.id).first()
            if addr:
                Address.query.filter_by(user_id=current_user.id).update({"is_default": False})
                addr.is_default = True
                db.session.commit()
                flash("Default address updated.", "success")
            return redirect(url_for("customer.addresses_page"))
        else:
            label = clean_text(request.form.get("label", "Home"), 40) or "Home"
            recipient = clean_text(request.form.get("recipient_name", ""), 120)
            phone, phone_err = validate_phone(request.form.get("phone", ""))
            line1 = clean_text(request.form.get("line1", ""), 255)
            line2 = clean_text(request.form.get("line2", ""), 255)
            landmark = clean_text(request.form.get("landmark", ""), 160)
            city = clean_text(request.form.get("city", "Bengaluru"), 80) or "Bengaluru"
            pincode, pin_err = validate_pincode(request.form.get("pincode", ""))
            if len(recipient) < 2:
                errors["recipient_name"] = "Enter the recipient name."
            if phone_err:
                errors["phone"] = phone_err
            if len(line1) < 5:
                errors["line1"] = "Enter house/flat number and street."
            if pin_err:
                errors["pincode"] = pin_err

            if not errors:
                from app.services import geo_service
                lat_val, lng_val = None, None
                raw_lat = request.form.get("latitude", "").strip()
                raw_lng = request.form.get("longitude", "").strip()
                if raw_lat and raw_lng:
                    coords, coord_err = geo_service.validate_coords(raw_lat, raw_lng)
                    if not coord_err and coords:
                        lat_val, lng_val = coords
                if lat_val is None:
                    lat_val, lng_val = geo_service.coords_for_area(line2 or city, Address.query.count() + 1)

                is_default = bool(request.form.get("is_default")) or Address.query.filter_by(user_id=current_user.id).count() == 0
                if is_default:
                    Address.query.filter_by(user_id=current_user.id).update({"is_default": False})
                edit_id = request.form.get("address_id", type=int)
                if edit_id:
                    addr = Address.query.filter_by(id=edit_id, user_id=current_user.id).first()
                    if addr:
                        addr.label = label
                        addr.recipient_name = recipient
                        addr.phone = phone
                        addr.line1 = line1
                        addr.line2 = line2
                        addr.landmark = landmark
                        addr.city = city
                        addr.pincode = pincode
                        addr.latitude = lat_val
                        addr.longitude = lng_val
                        addr.is_default = is_default
                        db.session.commit()
                        flash("Address updated.", "success")
                        return redirect(url_for("customer.addresses_page"))
                db.session.add(
                    Address(
                        user_id=current_user.id,
                        label=label,
                        recipient_name=recipient,
                        phone=phone,
                        line1=line1,
                        line2=line2,
                        landmark=landmark,
                        city=city,
                        pincode=pincode,
                        latitude=lat_val,
                        longitude=lng_val,
                        is_default=is_default,
                    )
                )
                db.session.commit()
                flash("Address saved.", "success")
                return redirect(url_for("customer.addresses_page"))

    addresses = Address.query.filter_by(user_id=current_user.id).order_by(Address.is_default.desc(), Address.updated_at.desc()).all()
    return render_template(
        "customer/addresses.html",
        addresses=addresses,
        errors=errors,
        ola_maps_api_key=current_app.config.get("OLA_MAPS_API_KEY", ""),
    )


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile_page():
    profile = CustomerProfile.query.filter_by(user_id=current_user.id).first()
    if profile is None:
        profile = CustomerProfile(user_id=current_user.id)
        db.session.add(profile)
        db.session.commit()

    errors = {}
    if request.method == "POST":
        name = clean_text(request.form.get("name", ""), 120)
        raw_phone = request.form.get("phone", "")
        diet_pref = clean_text(request.form.get("diet_preference", "all"), 20).lower()
        bio = clean_text(request.form.get("bio", ""), 300)
        if len(name) < 2:
            errors["name"] = "Enter your full name."
        phone = None
        if raw_phone.strip():
            phone, phone_err = validate_phone(raw_phone)
            if phone_err:
                errors["phone"] = phone_err
        if diet_pref not in ("all", "veg", "nonveg"):
            diet_pref = "all"
        if not errors:
            current_user.name = name
            current_user.phone = phone
            profile.diet_preference = diet_pref
            profile.bio = bio
            db.session.commit()
            flash("Profile saved.", "success")
            return redirect(url_for("customer.profile_page"))

    order_count = Order.query.filter_by(user_id=current_user.id).count()
    fav_count = Favourite.query.filter_by(user_id=current_user.id).count()
    addr_count = Address.query.filter_by(user_id=current_user.id).count()
    return render_template(
        "customer/profile.html",
        profile=profile,
        errors=errors,
        order_count=order_count,
        fav_count=fav_count,
        addr_count=addr_count,
    )


@bp.route("/help", methods=["GET", "POST"])
def help_page():
    errors = {}
    if request.method == "POST":
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login_page", next="/help"))
        subject = clean_text(request.form.get("subject", ""), 160)
        category = clean_text(request.form.get("category", "order"), 40)
        message = clean_multiline(request.form.get("message", ""), 1000)
        order_id = request.form.get("order_id", type=int)
        valid_order_id = None
        if order_id:
            owned = Order.query.filter_by(id=order_id, user_id=current_user.id).first()
            if owned:
                valid_order_id = owned.id
        if len(subject) < 4:
            errors["subject"] = "Enter a brief subject."
        if len(message) < 10:
            errors["message"] = "Describe your issue in at least 10 characters."
        if not errors:
            ticket = SupportTicket(
                ticket_number=f"TK-{secrets.token_hex(3).upper()}",
                user_id=current_user.id,
                order_id=valid_order_id,
                subject=subject,
                category=category,
                message=message,
                status="open",
            )
            db.session.add(ticket)
            db.session.commit()
            flash(f"Support ticket {ticket.ticket_number} submitted.", "success")
            return redirect(url_for("customer.help_page"))

    tickets = []
    orders = []
    if current_user.is_authenticated:
        tickets = (
            SupportTicket.query.filter_by(user_id=current_user.id)
            .order_by(SupportTicket.created_at.desc())
            .all()
        )
        orders = (
            Order.query.filter_by(user_id=current_user.id)
            .order_by(Order.created_at.desc())
            .limit(10)
            .all()
        )
    return render_template("customer/help.html", tickets=tickets, orders=orders, errors=errors)
