from datetime import datetime, timezone
from flask import current_app
from app.models import Coupon, Restaurant
from app.utils.formatting import format_inr, utcnow


class PricingError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _to_aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def validate_coupon(code: str | None, restaurant_id: int | None, food_total_paise: int) -> Coupon:
    normalized = (code or "").strip().upper()
    if not normalized:
        raise PricingError("Enter a coupon code.")

    coupon = Coupon.query.filter_by(code=normalized).first()
    if coupon is None or not coupon.is_active:
        raise PricingError("Coupon code is not valid.", 404)

    now = utcnow()
    valid_from = _to_aware(coupon.valid_from)
    valid_until = _to_aware(coupon.valid_until)
    if valid_from and now < valid_from:
        raise PricingError("This coupon is not active yet.")
    if valid_until and now > valid_until:
        raise PricingError("This coupon has expired.")
    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        raise PricingError("This coupon has reached its usage limit.")
    if coupon.restaurant_id is not None and restaurant_id is not None and coupon.restaurant_id != restaurant_id:
        raise PricingError("This coupon does not apply to the selected restaurant.")
    if food_total_paise < coupon.min_order_paise:
        raise PricingError(
            f"Minimum order of {format_inr(coupon.min_order_paise)} required for {coupon.code}."
        )
    return coupon


def compute_discount_paise(coupon: Coupon | None, food_total_paise: int) -> int:
    if coupon is None or food_total_paise <= 0:
        return 0
    if coupon.discount_type == "flat":
        discount = int(coupon.discount_value)
    else:
        discount = (food_total_paise * int(coupon.discount_value) + 50) // 100
        if coupon.max_discount_paise is not None:
            discount = min(discount, int(coupon.max_discount_paise))
    return max(0, min(discount, food_total_paise))


def calculate_totals(
    subtotal_paise: int,
    addons_paise: int,
    restaurant: Restaurant | None,
    coupon: Coupon | None = None,
) -> dict:
    food_total_paise = int(subtotal_paise) + int(addons_paise)
    discount_paise = 0
    coupon_error = None
    applied_coupon = None

    if coupon is not None and food_total_paise > 0:
        try:
            validated = validate_coupon(
                coupon.code,
                restaurant.id if restaurant else None,
                food_total_paise,
            )
            discount_paise = compute_discount_paise(validated, food_total_paise)
            applied_coupon = validated
        except PricingError as err:
            coupon_error = err.message

    taxable_paise = max(0, food_total_paise - discount_paise)
    tax_rate_bps = int(current_app.config.get("TAX_RATE_BPS", 500))
    tax_paise = (taxable_paise * tax_rate_bps + 5000) // 10000 if taxable_paise > 0 else 0
    delivery_fee_paise = int(restaurant.delivery_fee_paise) if (restaurant and food_total_paise > 0) else 0
    total_paise = taxable_paise + tax_paise + delivery_fee_paise

    return {
        "subtotal_paise": int(subtotal_paise),
        "subtotal_display": format_inr(subtotal_paise),
        "addons_paise": int(addons_paise),
        "addons_display": format_inr(addons_paise),
        "discount_paise": discount_paise,
        "discount_display": format_inr(discount_paise),
        "delivery_fee_paise": delivery_fee_paise,
        "delivery_fee_display": "Free" if delivery_fee_paise == 0 else format_inr(delivery_fee_paise),
        "tax_rate_percent": tax_rate_bps / 100,
        "tax_paise": tax_paise,
        "tax_display": format_inr(tax_paise),
        "total_paise": total_paise,
        "total_display": format_inr(total_paise),
        "applied_coupon": applied_coupon,
        "coupon_error": coupon_error,
    }
