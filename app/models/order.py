from app.extensions import db
from app.utils.formatting import format_inr, utcnow


class Coupon(db.Model):
    __tablename__ = "coupons"
    __table_args__ = (
        db.CheckConstraint("discount_value > 0", name="ck_coupons_value_pos"),
        db.CheckConstraint("min_order_paise >= 0", name="ck_coupons_min_order_nonneg"),
    )

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(260), nullable=False, default="")
    discount_type = db.Column(db.String(20), nullable=False, default="flat")
    discount_value = db.Column(db.Integer, nullable=False)
    max_discount_paise = db.Column(db.Integer, nullable=True)
    min_order_paise = db.Column(db.Integer, nullable=False, default=0)
    restaurant_id = db.Column(db.Integer, db.ForeignKey("restaurants.id", ondelete="SET NULL"), nullable=True, index=True)
    usage_limit = db.Column(db.Integer, nullable=True)
    used_count = db.Column(db.Integer, nullable=False, default=0)
    valid_from = db.Column(db.DateTime(timezone=True), nullable=True)
    valid_until = db.Column(db.DateTime(timezone=True), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    restaurant = db.relationship("Restaurant")

    def to_dict(self):
        label = (
            f"{format_inr(self.discount_value)} off"
            if self.discount_type == "flat"
            else f"{self.discount_value}% off"
        )
        return {
            "id": self.id,
            "code": self.code,
            "title": self.title,
            "description": self.description,
            "discount_type": self.discount_type,
            "discount_value": self.discount_value,
            "discount_label": label,
            "max_discount_paise": self.max_discount_paise,
            "max_discount_display": format_inr(self.max_discount_paise) if self.max_discount_paise else None,
            "min_order_paise": self.min_order_paise,
            "min_order_display": format_inr(self.min_order_paise),
            "restaurant_id": self.restaurant_id,
            "restaurant_name": self.restaurant.name if self.restaurant else "All kitchens",
            "valid_until": self.valid_until.isoformat() if self.valid_until else None,
            "is_active": self.is_active,
        }


class Order(db.Model):
    __tablename__ = "orders"
    __table_args__ = (
        db.CheckConstraint("subtotal_paise >= 0", name="ck_orders_subtotal_nonneg"),
        db.CheckConstraint("total_paise >= 0", name="ck_orders_total_nonneg"),
    )

    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(32), unique=True, nullable=False, index=True)
    idempotency_key = db.Column(db.String(80), unique=True, nullable=True, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey("restaurants.id", ondelete="SET NULL"), nullable=True, index=True)
    restaurant_name = db.Column(db.String(140), nullable=False)
    address_id = db.Column(db.Integer, db.ForeignKey("addresses.id", ondelete="SET NULL"), nullable=True)
    recipient_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    delivery_address = db.Column(db.Text, nullable=False)
    coupon_code = db.Column(db.String(40), nullable=False, default="")
    payment_method = db.Column(db.String(24), nullable=False, default="cod")
    payment_status = db.Column(db.String(24), nullable=False, default="pending")
    status = db.Column(db.String(30), nullable=False, default="placed", index=True)
    notes = db.Column(db.String(300), nullable=False, default="")
    subtotal_paise = db.Column(db.Integer, nullable=False, default=0)
    addons_paise = db.Column(db.Integer, nullable=False, default=0)
    discount_paise = db.Column(db.Integer, nullable=False, default=0)
    delivery_fee_paise = db.Column(db.Integer, nullable=False, default=0)
    tax_paise = db.Column(db.Integer, nullable=False, default=0)
    total_paise = db.Column(db.Integer, nullable=False, default=0)
    estimated_minutes = db.Column(db.Integer, nullable=False, default=35)
    rider_lat = db.Column(db.Float, nullable=True)
    rider_lng = db.Column(db.Float, nullable=True)
    rider_heading = db.Column(db.Float, nullable=True)
    rider_updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    rider_pin = db.Column(db.String(6), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="orders")
    restaurant = db.relationship("Restaurant")
    items = db.relationship("OrderItem", back_populates="order", cascade="all, delete-orphan", order_by="OrderItem.id")
    payments = db.relationship("Payment", back_populates="order", cascade="all, delete-orphan", order_by="Payment.created_at.desc()")
    status_history = db.relationship("OrderStatusHistory", back_populates="order", cascade="all, delete-orphan", order_by="OrderStatusHistory.created_at, OrderStatusHistory.id")
    rating = db.relationship("Rating", back_populates="order", uselist=False, cascade="all, delete-orphan")

    def to_dict(self, include_history: bool = False, include_rider_pin: bool = False):
        data = {
            "id": self.id,
            "order_number": self.order_number,
            "restaurant_id": self.restaurant_id,
            "restaurant_name": self.restaurant_name,
            "recipient_name": self.recipient_name,
            "phone": self.phone,
            "delivery_address": self.delivery_address,
            "coupon_code": self.coupon_code,
            "payment_method": self.payment_method,
            "payment_status": self.payment_status,
            "status": self.status,
            "notes": self.notes,
            "subtotal_paise": self.subtotal_paise,
            "subtotal_display": format_inr(self.subtotal_paise),
            "addons_paise": self.addons_paise,
            "addons_display": format_inr(self.addons_paise),
            "discount_paise": self.discount_paise,
            "discount_display": format_inr(self.discount_paise),
            "delivery_fee_paise": self.delivery_fee_paise,
            "delivery_fee_display": "Free" if self.delivery_fee_paise == 0 else format_inr(self.delivery_fee_paise),
            "tax_paise": self.tax_paise,
            "tax_display": format_inr(self.tax_paise),
            "total_paise": self.total_paise,
            "total_display": format_inr(self.total_paise),
            "estimated_minutes": self.estimated_minutes,
            "rider_lat": self.rider_lat,
            "rider_lng": self.rider_lng,
            "rider_heading": self.rider_heading,
            "rider_updated_at": self.rider_updated_at.isoformat() if self.rider_updated_at else None,
            "item_count": sum(i.quantity for i in self.items),
            "has_rating": self.rating is not None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "items": [i.to_dict() for i in self.items],
        }
        if include_history:
            data["status_history"] = [h.to_dict() for h in self.status_history]
            data["payments"] = [p.to_dict() for p in self.payments]
        if include_rider_pin:
            data["rider_pin"] = self.rider_pin
        return data


class OrderItem(db.Model):
    __tablename__ = "order_items"
    __table_args__ = (
        db.CheckConstraint("quantity > 0", name="ck_order_items_qty_pos"),
    )

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    dish_id = db.Column(db.Integer, db.ForeignKey("dishes.id", ondelete="SET NULL"), nullable=True)
    dish_name = db.Column(db.String(140), nullable=False)
    is_veg = db.Column(db.Boolean, nullable=False, default=True)
    unit_price_paise = db.Column(db.Integer, nullable=False)
    addons_unit_paise = db.Column(db.Integer, nullable=False, default=0)
    quantity = db.Column(db.Integer, nullable=False)
    line_total_paise = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    order = db.relationship("Order", back_populates="items")
    addons = db.relationship("OrderItemAddon", back_populates="order_item", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "dish_id": self.dish_id,
            "dish_name": self.dish_name,
            "is_veg": self.is_veg,
            "unit_price_paise": self.unit_price_paise,
            "unit_price_display": format_inr(self.unit_price_paise),
            "addons_unit_paise": self.addons_unit_paise,
            "quantity": self.quantity,
            "line_total_paise": self.line_total_paise,
            "line_total_display": format_inr(self.line_total_paise),
            "addons": [a.to_dict() for a in self.addons],
        }


class OrderItemAddon(db.Model):
    __tablename__ = "order_item_addons"

    id = db.Column(db.Integer, primary_key=True)
    order_item_id = db.Column(db.Integer, db.ForeignKey("order_items.id", ondelete="CASCADE"), nullable=False, index=True)
    addon_id = db.Column(db.Integer, db.ForeignKey("dish_addons.id", ondelete="SET NULL"), nullable=True)
    group_name = db.Column(db.String(100), nullable=False)
    addon_name = db.Column(db.String(100), nullable=False)
    price_paise = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    order_item = db.relationship("OrderItem", back_populates="addons")

    def to_dict(self):
        return {
            "id": self.id,
            "group_name": self.group_name,
            "addon_name": self.addon_name,
            "price_paise": self.price_paise,
            "price_display": "Free" if self.price_paise == 0 else f"+{format_inr(self.price_paise)}",
        }


class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    idempotency_key = db.Column(db.String(80), unique=True, nullable=False, index=True)
    method = db.Column(db.String(24), nullable=False)
    amount_paise = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(24), nullable=False, default="pending")
    provider_ref = db.Column(db.String(80), nullable=False, default="")
    failure_reason = db.Column(db.String(200), nullable=False, default="")
    is_simulation = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    order = db.relationship("Order", back_populates="payments")

    def to_dict(self):
        return {
            "id": self.id,
            "order_id": self.order_id,
            "method": self.method,
            "amount_paise": self.amount_paise,
            "amount_display": format_inr(self.amount_paise),
            "status": self.status,
            "provider_ref": self.provider_ref,
            "failure_reason": self.failure_reason,
            "is_simulation": self.is_simulation,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class OrderStatusHistory(db.Model):
    __tablename__ = "order_status_history"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    from_status = db.Column(db.String(30), nullable=True)
    to_status = db.Column(db.String(30), nullable=False)
    changed_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    note = db.Column(db.String(240), nullable=False, default="")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    order = db.relationship("Order", back_populates="status_history")

    def to_dict(self):
        return {
            "id": self.id,
            "from_status": self.from_status,
            "to_status": self.to_status,
            "note": self.note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
