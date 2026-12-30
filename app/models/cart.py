from app.extensions import db
from app.utils.formatting import utcnow


class Cart(db.Model):
    __tablename__ = "carts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey("restaurants.id", ondelete="SET NULL"), nullable=True, index=True)
    coupon_id = db.Column(db.Integer, db.ForeignKey("coupons.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="cart")
    restaurant = db.relationship("Restaurant")
    coupon = db.relationship("Coupon")
    items = db.relationship("CartItem", back_populates="cart", cascade="all, delete-orphan", order_by="CartItem.created_at, CartItem.id")


class CartItem(db.Model):
    __tablename__ = "cart_items"
    __table_args__ = (
        db.CheckConstraint("quantity > 0", name="ck_cart_items_qty_pos"),
    )

    id = db.Column(db.Integer, primary_key=True)
    cart_id = db.Column(db.Integer, db.ForeignKey("carts.id", ondelete="CASCADE"), nullable=False, index=True)
    dish_id = db.Column(db.Integer, db.ForeignKey("dishes.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    special_instructions = db.Column(db.String(250), nullable=False, default="")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    cart = db.relationship("Cart", back_populates="items")
    dish = db.relationship("Dish")
    selected_addons = db.relationship("CartItemAddon", back_populates="cart_item", cascade="all, delete-orphan")


class CartItemAddon(db.Model):
    __tablename__ = "cart_item_addons"
    __table_args__ = (
        db.UniqueConstraint("cart_item_id", "addon_id", name="uq_cart_item_addon"),
    )

    id = db.Column(db.Integer, primary_key=True)
    cart_item_id = db.Column(db.Integer, db.ForeignKey("cart_items.id", ondelete="CASCADE"), nullable=False, index=True)
    addon_id = db.Column(db.Integer, db.ForeignKey("dish_addons.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    cart_item = db.relationship("CartItem", back_populates="selected_addons")
    addon = db.relationship("DishAddon")
