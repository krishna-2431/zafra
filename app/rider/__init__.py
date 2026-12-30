import hmac
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from flask_login import current_user
from app.extensions import db, limiter
from app.models import Order, OrderStatusHistory
from app.realtime import (
    RIDER_SESSION_KEY,
    emit_order_status_update,
    get_order_geo_context,
    grant_rider_access,
    user_can_push_rider_location,
)
from app.services import order_service
from app.utils.formatting import clean_text

bp = Blueprint("rider", __name__, url_prefix="/rider")

RIDER_ALLOWED_TRANSITIONS = {
    "ready_for_pickup": ["out_for_delivery"],
    "out_for_delivery": ["delivered"],
}


@bp.route("", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def rider_login():
    error = None
    order_number_val = ""
    if request.method == "POST":
        order_number_val = clean_text(request.form.get("order_number", ""), 32).upper()
        pin = clean_text(request.form.get("rider_pin", ""), 12)
        if not order_number_val or not pin:
            error = "Enter both the order number and 6-digit rider PIN."
        else:
            order = Order.query.filter_by(order_number=order_number_val).first()
            valid = (
                order is not None
                and order.status != "cancelled"
                and bool(order.rider_pin)
                and hmac.compare_digest(order.rider_pin, pin)
            )
            if not valid:
                error = "Invalid order number or rider PIN."
            else:
                grant_rider_access(order.id)
                return redirect(url_for("rider.track_order", order_id=order.id))
    return render_template("rider/login.html", error=error, order_number_val=order_number_val)


@bp.get("/track/<int:order_id>")
def track_order(order_id: int):
    order = db.session.get(Order, order_id)
    if order is None or not user_can_push_rider_location(current_user, order):
        flash("Enter the order number and rider PIN to open live delivery tracking.", "error")
        return redirect(url_for("rider.rider_login"))
    allowed_next = RIDER_ALLOWED_TRANSITIONS.get(order.status, [])
    return render_template(
        "rider/track.html",
        order=order.to_dict(include_history=True),
        geo=get_order_geo_context(order),
        allowed_next=allowed_next,
    )


@bp.post("/track/<int:order_id>/status")
def update_status(order_id: int):
    order = db.session.get(Order, order_id)
    if order is None or not user_can_push_rider_location(current_user, order):
        abort(403)
    target = clean_text(request.form.get("status", ""), 30)
    allowed = RIDER_ALLOWED_TRANSITIONS.get(order.status, [])
    if target not in allowed:
        flash("Invalid status change for this order.", "error")
        return redirect(url_for("rider.track_order", order_id=order.id))

    prev = order.status
    order.status = target
    if target == "delivered" and order.payment_method == "cod":
        order.payment_status = "paid"
    note = "Picked up and out for delivery." if target == "out_for_delivery" else "Delivered to customer."
    actor_id = current_user.id if current_user.is_authenticated else None
    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=prev,
            to_status=target,
            changed_by_user_id=actor_id,
            note=note,
        )
    )
    db.session.commit()
    emit_order_status_update(order)
    flash(f"Order marked {target.replace('_', ' ')}.", "success")
    return redirect(url_for("rider.track_order", order_id=order.id))


@bp.post("/logout")
def rider_logout():
    session.pop(RIDER_SESSION_KEY, None)
    session.modified = True
    return redirect(url_for("rider.rider_login"))
