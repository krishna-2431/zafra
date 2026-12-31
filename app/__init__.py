from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from flask import Flask, render_template, request, session
from flask_login import current_user
from flask_wtf.csrf import CSRFError, generate_csrf
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.middleware.proxy_fix import ProxyFix
from config import get_config
from app.extensions import csrf, db, limiter, login_manager, migrate, socketio
from app.services import cart_service
from app.utils.formatting import api_error, format_inr


def _format_datetime(iso_str: str | None) -> str:
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str)
    except ValueError:
        return iso_str
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    try:
        dt = dt.astimezone(ZoneInfo("Asia/Kolkata"))
    except ZoneInfoNotFoundError:
        pass
    return dt.strftime("%d %b %Y, %I:%M %p").lstrip("0")


def _status_label(status: str) -> str:
    return {
        "placed": "Placed",
        "confirmed": "Confirmed",
        "preparing": "Preparing",
        "ready_for_pickup": "Ready for Pickup",
        "out_for_delivery": "Out for Delivery",
        "delivered": "Delivered",
        "cancelled": "Cancelled",
        "pending": "Pending",
        "paid": "Paid",
        "failed": "Failed",
        "refunded": "Refunded",
        "succeeded": "Succeeded",
        "open": "Open",
        "in_progress": "In Progress",
        "resolved": "Resolved",
        "cod": "Cash on Delivery",
        "mock_online": "Online Payment (Simulated)",
    }.get(status, status.replace("_", " ").title())


def create_app(config_object=None) -> Flask:
    app = Flask(__name__)
    cfg = config_object or get_config()
    app.config.from_object(cfg)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)
    socketio.init_app(app)

    from app import models, realtime  # noqa: F401
    realtime.register_socket_events()

    @login_manager.user_loader
    def load_user(user_id: str):
        return db.session.get(models.User, int(user_id)) if user_id and user_id.isdigit() else None

    @login_manager.unauthorized_handler
    def handle_unauthorized():
        if request.path.startswith("/api/"):
            return api_error("Please sign in to continue.", 401, code="auth_required")
        from flask import redirect, url_for
        return redirect(url_for("auth.login_page", next=request.full_path.rstrip("?")))

    from app.auth import bp as auth_bp
    from app.customer import bp as customer_bp
    from app.restaurants import bp as restaurants_bp
    from app.cart import bp as cart_bp
    from app.payments import bp as payments_bp
    from app.orders import bp as orders_bp
    from app.owner import bp as owner_bp
    from app.rider import bp as rider_bp
    from app.api import bp as api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(customer_bp)
    app.register_blueprint(restaurants_bp)
    app.register_blueprint(cart_bp)
    app.register_blueprint(payments_bp)
    app.register_blueprint(orders_bp)
    app.register_blueprint(owner_bp)
    app.register_blueprint(rider_bp)
    app.register_blueprint(api_bp)

    admin_path = app.config.get("ADMIN_PATH", "")
    if admin_path and admin_path.lower() != "admin":
        from app.admin import create_admin_blueprint
        app.register_blueprint(create_admin_blueprint(admin_path))

    @app.context_processor
    def inject_globals():
        cart_summary = {"item_count": 0, "total_display": "₹0", "restaurant": None}
        skip_cart = (
            request.path.startswith("/owner")
            or request.path.startswith("/rider")
            or (admin_path and request.path.startswith(f"/{admin_path}"))
        )
        if current_user.is_authenticated and not skip_cart:
            try:
                c = cart_service.build_cart_payload(current_user)
                cart_summary = {
                    "item_count": c["item_count"],
                    "total_display": c["total_display"],
                    "restaurant": c["restaurant"],
                }
            except SQLAlchemyError:
                db.session.rollback()
        selected_location = session.get("selected_location") or {
            "label": app.config["DEFAULT_CITY"],
            "city": app.config["DEFAULT_CITY"],
            "area": "",
            "lat": 12.9716,
            "lng": 77.5946,
            "formatted_address": app.config["DEFAULT_CITY"],
        }
        return {
            "brand_name": app.config["BRAND_NAME"],
            "brand_tagline": app.config["BRAND_TAGLINE"],
            "default_city": app.config["DEFAULT_CITY"],
            "selected_location": selected_location,
            "csrf_token_value": generate_csrf(),
            "nav_cart": cart_summary,
        }

    app.jinja_env.filters["inr"] = format_inr
    app.jinja_env.filters["dt"] = _format_datetime
    app.jinja_env.filters["status_label"] = _status_label

    @app.errorhandler(CSRFError)
    def handle_csrf_error(err):
        if request.path.startswith("/api/"):
            return api_error("Invalid or missing CSRF token.", 403, code="csrf_failed")
        return render_template("errors/500.html", message="Your form token expired. Refresh and try again."), 403

    @app.errorhandler(403)
    def handle_403(_err):
        if request.path.startswith("/api/"):
            return api_error("Access denied.", 403)
        return render_template("errors/404.html", code="403", message="You do not have permission to view this page."), 403

    @app.errorhandler(404)
    def handle_404(_err):
        if request.path.startswith("/api/"):
            return api_error("Endpoint not found.", 404)
        return render_template("errors/404.html", code="404", message="We could not find that page."), 404

    @app.errorhandler(429)
    def handle_429(_err):
        if request.path.startswith("/api/"):
            return api_error("Too many requests. Please wait a minute and try again.", 429)
        return render_template("errors/500.html", message="Too many attempts. Please wait a minute and try again."), 429

    @app.errorhandler(500)
    def handle_500(_err):
        db.session.rollback()
        if request.path.startswith("/api/"):
            return api_error("Something went wrong on our side.", 500)
        return render_template("errors/500.html"), 500

    return app
