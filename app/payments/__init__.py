import secrets
from flask import Blueprint, abort, redirect, render_template, url_for
from flask_login import current_user, login_required
from app.models import Order

bp = Blueprint("payments", __name__, url_prefix="/payment")


@bp.get("/mock/<int:order_id>")
@login_required
def mock_payment_page(order_id: int):
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first()
    if order is None:
        abort(404)
    if order.payment_method != "mock_online":
        return redirect(url_for("orders.order_success", order_id=order.id))
    if order.payment_status == "paid":
        return redirect(url_for("orders.order_success", order_id=order.id))
    return render_template(
        "checkout/mock_payment.html",
        order=order.to_dict(include_history=True),
        payment_key=f"pay-{order.id}-{secrets.token_hex(8)}",
    )
