from flask import Blueprint, abort, render_template, request
from flask_login import current_user, login_required
from app.models import Order
from app.realtime import get_order_geo_context
from app.services import order_service

bp = Blueprint("orders", __name__, url_prefix="/orders")


TRACKING_STAGES = [
    ("placed", "Order placed", "Received by our platform"),
    ("confirmed", "Confirmed", "Accepted by the kitchen"),
    ("preparing", "Preparing", "Cooking your dishes fresh"),
    ("ready_for_pickup", "Ready for pickup", "Packed and sealed"),
    ("out_for_delivery", "Out for delivery", "Simulated rider dispatch"),
    ("delivered", "Delivered", "Enjoy your meal"),
]


@bp.get("")
@login_required
def order_history():
    page = request.args.get("page", 1, type=int) or 1
    data = order_service.list_customer_orders(current_user, page=page, per_page=10)
    return render_template(
        "orders/history.html",
        orders=data["orders"],
        pagination=data["pagination"],
    )


@bp.get("/<int:order_id>")
@login_required
def order_detail(order_id: int):
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first()
    if order is None:
        abort(404)
    return render_template(
        "orders/detail.html",
        order=order.to_dict(include_history=True),
        rating=order.rating.to_dict() if order.rating else None,
        can_cancel=order.status in order_service.CUSTOMER_CANCELLABLE,
        can_rate=order.status == "delivered" and order.rating is None,
    )


@bp.get("/success/<int:order_id>")
@login_required
def order_success(order_id: int):
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first()
    if order is None:
        abort(404)
    return render_template("orders/success.html", order=order.to_dict())


@bp.get("/tracking/<int:order_id>")
@login_required
def order_tracking(order_id: int):
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first()
    if order is None:
        abort(404)
    stage_keys = [s[0] for s in TRACKING_STAGES]
    current_idx = stage_keys.index(order.status) if order.status in stage_keys else -1
    return render_template(
        "orders/tracking.html",
        order=order.to_dict(include_history=True),
        geo=get_order_geo_context(order),
        stages=TRACKING_STAGES,
        current_idx=current_idx,
    )
