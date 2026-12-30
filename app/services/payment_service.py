import secrets
from app.extensions import db
from app.models import Order, OrderStatusHistory, Payment, User
from app.utils.formatting import clean_text


class PaymentError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def process_mock_payment(user: User, order_id: int, outcome: str, idempotency_key: str) -> Payment:
    order = Order.query.filter_by(id=order_id, user_id=user.id).first()
    if order is None:
        raise PaymentError("Order not found.", 404)
    if order.payment_method != "mock_online":
        raise PaymentError("This order uses Cash on Delivery.", 400)
    if order.status == "cancelled":
        raise PaymentError("Cannot pay for a cancelled order.", 400)

    key = clean_text(idempotency_key, 80)
    if not key:
        raise PaymentError("Missing idempotency key for payment.", 400)

    existing = Payment.query.filter_by(idempotency_key=key).first()
    if existing is not None:
        if existing.order_id != order.id:
            raise PaymentError("Payment key belongs to another order.", 409)
        return existing

    already_paid = Payment.query.filter_by(order_id=order.id, status="succeeded").first()
    if already_paid is not None:
        return already_paid

    outcome_clean = clean_text(outcome, 20).lower()
    if outcome_clean not in ("success", "fail"):
        raise PaymentError("Outcome must be 'success' or 'fail'.", 400)

    provider_ref = f"SIM-{secrets.token_hex(4).upper()}"
    if outcome_clean == "success":
        payment = Payment(
            order_id=order.id,
            idempotency_key=key,
            method="mock_online",
            amount_paise=order.total_paise,
            status="succeeded",
            provider_ref=provider_ref,
            failure_reason="",
            is_simulation=True,
        )
        prev_status = order.status
        order.payment_status = "paid"
        if order.status == "placed":
            order.status = "confirmed"
            db.session.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=prev_status,
                    to_status="confirmed",
                    changed_by_user_id=user.id,
                    note=f"Simulated online payment succeeded ({provider_ref}).",
                )
            )
    else:
        payment = Payment(
            order_id=order.id,
            idempotency_key=key,
            method="mock_online",
            amount_paise=order.total_paise,
            status="failed",
            provider_ref=provider_ref,
            failure_reason="Simulated payment declined by test gateway.",
            is_simulation=True,
        )
        order.payment_status = "failed"

    db.session.add(payment)
    db.session.commit()
    return payment
