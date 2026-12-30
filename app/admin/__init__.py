from datetime import timedelta
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash
from app.extensions import db, limiter
from app.models import (
    Coupon,
    Dish,
    Order,
    OrderStatusHistory,
    Restaurant,
    RestaurantOwner,
    SupportTicket,
    User,
)
from app.realtime import emit_order_status_update, get_order_geo_context
from app.services import order_service
from app.utils.decorators import admin_required
from app.utils.formatting import clean_text, format_inr, parse_int, slugify, utcnow, validate_email


def create_admin_blueprint(admin_path: str) -> Blueprint:
    bp = Blueprint("admin", __name__, url_prefix=f"/{admin_path}")

    @bp.after_request
    def _no_index(response):
        response.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
        response.headers["Cache-Control"] = "no-store"
        return response

    @bp.route("/", methods=["GET"])
    def root():
        if current_user.is_authenticated and current_user.role == "admin":
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("admin.login"))

    @bp.route("/login", methods=["GET", "POST"])
    @limiter.limit("6 per minute", methods=["POST"])
    def login():
        if current_user.is_authenticated and current_user.role == "admin":
            return redirect(url_for("admin.dashboard"))
        error = None
        email_val = ""
        if request.method == "POST":
            email, email_err = validate_email(request.form.get("email", ""))
            password = request.form.get("password", "")
            email_val = request.form.get("email", "").strip()
            if email_err or not password:
                error = "Invalid credentials."
            else:
                user = User.query.filter_by(email=email, role="admin").first()
                if user is None or not user.is_active or not check_password_hash(user.password_hash, password):
                    error = "Invalid credentials."
                else:
                    login_user(user, remember=False)
                    return redirect(url_for("admin.dashboard"))
        return render_template("admin/login.html", error=error, email_val=email_val)

    @bp.post("/logout")
    @admin_required
    def logout():
        logout_user()
        return redirect(url_for("customer.home"))

    @bp.get("/dashboard")
    @admin_required
    def dashboard():
        all_orders = Order.query.order_by(Order.created_at.desc()).all()
        delivered_rev = sum(o.total_paise for o in all_orders if o.status == "delivered")
        stats = {
            "total_users": User.query.count(),
            "customers": User.query.filter_by(role="customer").count(),
            "owners": User.query.filter_by(role="owner").count(),
            "restaurants": Restaurant.query.count(),
            "dishes": Dish.query.count(),
            "orders": len(all_orders),
            "revenue_display": format_inr(delivered_rev),
            "open_tickets": SupportTicket.query.filter(SupportTicket.status != "resolved").count(),
        }
        recent_orders = [o.to_dict() for o in all_orders[:8]]
        recent_tickets = SupportTicket.query.order_by(SupportTicket.created_at.desc()).limit(5).all()
        return render_template(
            "admin/dashboard.html",
            stats=stats,
            recent_orders=recent_orders,
            recent_tickets=recent_tickets,
        )

    @bp.route("/users", methods=["GET", "POST"])
    @admin_required
    def users():
        if request.method == "POST":
            action = request.form.get("action", "")
            if action == "toggle_active":
                uid = request.form.get("user_id", type=int)
                u = db.session.get(User, uid) if uid else None
                if u and u.id != current_user.id and u.role != "admin":
                    u.is_active_account = not u.is_active_account
                    db.session.commit()
                    flash(f"Updated status for {u.email}.", "success")
            elif action == "create_owner":
                name = clean_text(request.form.get("name", ""), 120)
                email, email_err = validate_email(request.form.get("email", ""))
                password = request.form.get("password", "")
                rest_id = request.form.get("restaurant_id", type=int)
                rest = db.session.get(Restaurant, rest_id) if rest_id else None
                if len(name) < 2 or email_err or len(password) < 8 or rest is None:
                    flash("Enter valid name, email, 8+ char password, and restaurant.", "error")
                elif User.query.filter_by(email=email).first():
                    flash("That email already exists.", "error")
                else:
                    owner = User(
                        name=name,
                        email=email,
                        password_hash=generate_password_hash(password),
                        role="owner",
                    )
                    db.session.add(owner)
                    db.session.flush()
                    db.session.add(RestaurantOwner(user_id=owner.id, restaurant_id=rest.id, is_primary=True))
                    db.session.commit()
                    flash(f"Owner account created for {rest.name}.", "success")
            return redirect(url_for("admin.users"))

        role_filter = request.args.get("role", "all").strip().lower()
        q = User.query
        if role_filter in ("customer", "owner", "admin"):
            q = q.filter_by(role=role_filter)
        user_rows = q.order_by(User.created_at.desc()).all()
        restaurants = Restaurant.query.order_by(Restaurant.name).all()
        return render_template("admin/users.html", users=user_rows, restaurants=restaurants, role_filter=role_filter)

    @bp.route("/restaurants", methods=["GET", "POST"])
    @admin_required
    def restaurants():
        if request.method == "POST":
            action = request.form.get("action", "")
            if action == "toggle_open":
                rid = request.form.get("restaurant_id", type=int)
                r = db.session.get(Restaurant, rid) if rid else None
                if r:
                    r.is_open = not r.is_open
                    db.session.commit()
                    flash(f"{r.name} is now {'Open' if r.is_open else 'Closed'}.", "success")
            elif action == "toggle_active":
                rid = request.form.get("restaurant_id", type=int)
                r = db.session.get(Restaurant, rid) if rid else None
                if r:
                    r.is_active = not r.is_active
                    db.session.commit()
                    flash(f"{r.name} visibility updated.", "success")
            elif action == "create":
                name = clean_text(request.form.get("name", ""), 140)
                cuisine = clean_text(request.form.get("cuisine", ""), 120)
                area = clean_text(request.form.get("area", ""), 100)
                if len(name) < 2 or not cuisine or not area:
                    flash("Name, cuisine, and area are required.", "error")
                else:
                    base_slug = slugify(name)
                    slug = base_slug
                    n = 2
                    while Restaurant.query.filter_by(slug=slug).first():
                        slug = f"{base_slug}-{n}"
                        n += 1
                    r = Restaurant(
                        name=name,
                        slug=slug,
                        cuisine=cuisine,
                        area=area,
                        description=clean_text(request.form.get("description", ""), 300),
                        cover_image="/static/images/fallback-dish.svg",
                        logo_image="/static/images/fallback-dish.svg",
                        delivery_time_mins=parse_int(request.form.get("delivery_time_mins", 30), 10, 120) or 30,
                        delivery_fee_paise=(parse_int(request.form.get("delivery_fee_rupees", 25), 0, 500) or 0) * 100,
                        min_order_paise=(parse_int(request.form.get("min_order_rupees", 149), 0, 5000) or 0) * 100,
                        is_pure_veg=bool(request.form.get("is_pure_veg")),
                    )
                    db.session.add(r)
                    db.session.commit()
                    flash(f"Added restaurant {r.name}.", "success")
            return redirect(url_for("admin.restaurants"))

        rows = Restaurant.query.order_by(Restaurant.name).all()
        return render_template("admin/restaurants.html", restaurants=rows)

    @bp.get("/orders")
    @admin_required
    def orders():
        status_filter = request.args.get("status", "all").strip().lower()
        q = Order.query
        if status_filter and status_filter != "all":
            q = q.filter_by(status=status_filter)
        rows = q.order_by(Order.created_at.desc(), Order.id.desc()).limit(100).all()
        return render_template("admin/orders.html", orders=[o.to_dict() for o in rows], status_filter=status_filter)

    @bp.get("/track")
    @admin_required
    def track():
        query_num = clean_text(request.args.get("order_number", ""), 32).upper()
        recent = Order.query.order_by(Order.created_at.desc(), Order.id.desc()).limit(8).all()
        order = None
        error = None
        geo = None
        allowed_next = []
        if query_num:
            order = Order.query.filter_by(order_number=query_num).first()
            if order is None:
                error = f"No order found matching '{query_num}'."
            else:
                geo = get_order_geo_context(order)
                allowed_next = sorted(order_service.VALID_TRANSITIONS.get(order.status, set()))
        return render_template(
            "admin/track.html",
            query_num=query_num,
            order=order.to_dict(include_history=True, include_rider_pin=True) if order else None,
            geo=geo,
            allowed_next=allowed_next,
            recent_orders=recent,
            error=error,
        )

    @bp.post("/track/<int:order_id>/status")
    @admin_required
    def track_update_status(order_id: int):
        order = db.session.get(Order, order_id)
        if order is None:
            abort(404)
        nxt = clean_text(request.form.get("status", ""), 30)
        note = clean_text(request.form.get("note", ""), 240) or f"Updated by admin to {nxt.replace('_', ' ')}."
        allowed = order_service.VALID_TRANSITIONS.get(order.status, set())
        if nxt not in allowed:
            flash("Invalid status transition for this order.", "error")
        else:
            prev = order.status
            order.status = nxt
            if nxt == "delivered" and order.payment_method == "cod":
                order.payment_status = "paid"
            db.session.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=prev,
                    to_status=nxt,
                    changed_by_user_id=current_user.id,
                    note=note,
                )
            )
            db.session.commit()
            emit_order_status_update(order)
            flash(f"{order.order_number} marked {nxt.replace('_', ' ')}.", "success")
        return redirect(url_for("admin.track", order_number=order.order_number))

    @bp.route("/coupons", methods=["GET", "POST"])
    @admin_required
    def coupons():
        if request.method == "POST":
            action = request.form.get("action", "")
            if action == "toggle":
                cid = request.form.get("coupon_id", type=int)
                c = db.session.get(Coupon, cid) if cid else None
                if c:
                    c.is_active = not c.is_active
                    db.session.commit()
                    flash(f"Coupon {c.code} updated.", "success")
            elif action == "create":
                code = clean_text(request.form.get("code", ""), 40).upper()
                title = clean_text(request.form.get("title", ""), 120)
                dtype = request.form.get("discount_type", "flat")
                raw_val = parse_int(request.form.get("discount_value", 0), 1, 100000)
                min_order = (parse_int(request.form.get("min_order_rupees", 0), 0, 50000) or 0) * 100
                days = parse_int(request.form.get("valid_days", 90), 1, 3650) or 90
                if not code or not title or not raw_val or dtype not in ("flat", "percent"):
                    flash("Fill all coupon fields accurately.", "error")
                elif Coupon.query.filter_by(code=code).first():
                    flash("Coupon code already exists.", "error")
                else:
                    val = raw_val * 100 if dtype == "flat" else min(raw_val, 100)
                    max_disc = parse_int(request.form.get("max_discount_rupees", 0), 1, 100000)
                    c = Coupon(
                        code=code,
                        title=title,
                        description=clean_text(request.form.get("description", ""), 260),
                        discount_type=dtype,
                        discount_value=val,
                        max_discount_paise=max_disc * 100 if max_disc else None,
                        min_order_paise=min_order,
                        valid_from=utcnow(),
                        valid_until=utcnow() + timedelta(days=days),
                        is_active=True,
                    )
                    db.session.add(c)
                    db.session.commit()
                    flash(f"Created coupon {c.code}.", "success")
            return redirect(url_for("admin.coupons"))

        rows = Coupon.query.order_by(Coupon.created_at.desc()).all()
        return render_template("admin/coupons.html", coupons=[c.to_dict() for c in rows])

    @bp.route("/tickets", methods=["GET", "POST"])
    @admin_required
    def tickets():
        if request.method == "POST":
            tid = request.form.get("ticket_id", type=int)
            new_status = clean_text(request.form.get("status", "open"), 24)
            t = db.session.get(SupportTicket, tid) if tid else None
            if t and new_status in ("open", "in_progress", "resolved"):
                t.status = new_status
                db.session.commit()
                flash(f"Ticket {t.ticket_number} marked {new_status.replace('_', ' ')}.", "success")
            return redirect(url_for("admin.tickets"))

        rows = SupportTicket.query.order_by(SupportTicket.created_at.desc()).all()
        return render_template("admin/tickets.html", tickets=rows)

    return bp
