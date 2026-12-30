import secrets
from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required
from app.models import Address, Coupon
from app.services import cart_service

bp = Blueprint("cart_views", __name__)


@bp.get("/cart")
@login_required
def cart_page():
    cart = cart_service.build_cart_payload(current_user)
    rest_id = cart["restaurant"]["id"] if cart["restaurant"] else None
    coupons = (
        Coupon.query.filter(
            Coupon.is_active.is_(True),
            (Coupon.restaurant_id.is_(None)) | (Coupon.restaurant_id == rest_id),
        )
        .order_by(Coupon.min_order_paise.asc())
        .all()
    )
    return render_template(
        "checkout/cart.html",
        cart=cart,
        coupons=[c.to_dict() for c in coupons],
    )


@bp.get("/checkout")
@login_required
def checkout_page():
    cart = cart_service.build_cart_payload(current_user)
    if not cart["items"]:
        return redirect(url_for("cart_views.cart_page"))
    addresses = (
        Address.query.filter_by(user_id=current_user.id)
        .order_by(Address.is_default.desc(), Address.updated_at.desc())
        .all()
    )
    idempotency_key = f"ord-{secrets.token_hex(12)}"
    return render_template(
        "checkout/checkout.html",
        cart=cart,
        addresses=[a.to_dict() for a in addresses],
        idempotency_key=idempotency_key,
    )
