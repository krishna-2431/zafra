from app.extensions import db
from app.utils.formatting import format_inr, utcnow


class Restaurant(db.Model):
    __tablename__ = "restaurants"
    __table_args__ = (
        db.CheckConstraint("delivery_fee_paise >= 0", name="ck_restaurants_delivery_fee_nonneg"),
        db.CheckConstraint("min_order_paise >= 0", name="ck_restaurants_min_order_nonneg"),
        db.CheckConstraint("delivery_time_mins > 0", name="ck_restaurants_delivery_time_pos"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False, index=True)
    slug = db.Column(db.String(140), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default="")
    cuisine = db.Column(db.String(120), nullable=False, index=True)
    area = db.Column(db.String(100), nullable=False, index=True)
    city = db.Column(db.String(80), nullable=False, default="Bengaluru")
    cover_image = db.Column(db.String(255), nullable=False)
    logo_image = db.Column(db.String(255), nullable=False)
    delivery_time_mins = db.Column(db.Integer, nullable=False, default=30)
    delivery_fee_paise = db.Column(db.Integer, nullable=False, default=3000)
    min_order_paise = db.Column(db.Integer, nullable=False, default=14900)
    avg_for_two_paise = db.Column(db.Integer, nullable=False, default=50000)
    opening_time = db.Column(db.String(10), nullable=False, default="11:00")
    closing_time = db.Column(db.String(10), nullable=False, default="23:00")
    is_open = db.Column(db.Boolean, nullable=False, default=True)
    is_pure_veg = db.Column(db.Boolean, nullable=False, default=False)
    is_featured = db.Column(db.Boolean, nullable=False, default=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    avg_rating = db.Column(db.Float, nullable=True, default=None, index=True)
    rating_count = db.Column(db.Integer, nullable=False, default=0)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    owners = db.relationship("RestaurantOwner", back_populates="restaurant", cascade="all, delete-orphan")
    categories = db.relationship("Category", back_populates="restaurant", cascade="all, delete-orphan", order_by="Category.sort_order, Category.id")
    dishes = db.relationship("Dish", back_populates="restaurant", cascade="all, delete-orphan")
    ratings = db.relationship("Rating", back_populates="restaurant", cascade="all, delete-orphan", order_by="Rating.created_at.desc()")
    favourites = db.relationship("Favourite", back_populates="restaurant", cascade="all, delete-orphan")

    def to_dict(self, is_favourited: bool = False):
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "cuisine": self.cuisine,
            "area": self.area,
            "city": self.city,
            "cover_image": self.cover_image,
            "logo_image": self.logo_image,
            "delivery_time_mins": self.delivery_time_mins,
            "delivery_fee_paise": self.delivery_fee_paise,
            "delivery_fee_display": "Free" if self.delivery_fee_paise == 0 else format_inr(self.delivery_fee_paise),
            "min_order_paise": self.min_order_paise,
            "min_order_display": format_inr(self.min_order_paise),
            "avg_for_two_paise": self.avg_for_two_paise,
            "avg_for_two_display": format_inr(self.avg_for_two_paise),
            "opening_time": self.opening_time,
            "closing_time": self.closing_time,
            "is_open": self.is_open,
            "is_pure_veg": self.is_pure_veg,
            "is_featured": self.is_featured,
            "avg_rating": round(self.avg_rating, 1) if self.avg_rating is not None else None,
            "rating_count": self.rating_count,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "is_favourited": is_favourited,
        }


class RestaurantOwner(db.Model):
    __tablename__ = "restaurant_owners"
    __table_args__ = (
        db.UniqueConstraint("user_id", "restaurant_id", name="uq_restaurant_owner_user_rest"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True)
    is_primary = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="owner_links")
    restaurant = db.relationship("Restaurant", back_populates="owners")


class Category(db.Model):
    __tablename__ = "categories"
    __table_args__ = (
        db.UniqueConstraint("restaurant_id", "slug", name="uq_category_restaurant_slug"),
    )

    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    slug = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(240), nullable=False, default="")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    restaurant = db.relationship("Restaurant", back_populates="categories")
    dishes = db.relationship("Dish", back_populates="category", order_by="Dish.sort_order, Dish.id")

    def to_dict(self):
        return {
            "id": self.id,
            "restaurant_id": self.restaurant_id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "sort_order": self.sort_order,
        }


class Dish(db.Model):
    __tablename__ = "dishes"
    __table_args__ = (
        db.UniqueConstraint("restaurant_id", "slug", name="uq_dish_restaurant_slug"),
        db.CheckConstraint("price_paise > 0", name="ck_dishes_price_pos"),
    )

    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(140), nullable=False, index=True)
    slug = db.Column(db.String(140), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    price_paise = db.Column(db.Integer, nullable=False)
    image_url = db.Column(db.String(255), nullable=False, default="/static/images/fallback-dish.svg")
    is_veg = db.Column(db.Boolean, nullable=False, default=True, index=True)
    is_bestseller = db.Column(db.Boolean, nullable=False, default=False)
    is_available = db.Column(db.Boolean, nullable=False, default=True, index=True)
    prep_time_mins = db.Column(db.Integer, nullable=False, default=20)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    restaurant = db.relationship("Restaurant", back_populates="dishes")
    category = db.relationship("Category", back_populates="dishes")
    addon_groups = db.relationship("DishAddonGroup", back_populates="dish", cascade="all, delete-orphan", order_by="DishAddonGroup.sort_order, DishAddonGroup.id")

    def to_dict(self, include_addons: bool = False):
        data = {
            "id": self.id,
            "restaurant_id": self.restaurant_id,
            "restaurant_name": self.restaurant.name if self.restaurant else "",
            "category_id": self.category_id,
            "category_name": self.category.name if self.category else "",
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "price_paise": self.price_paise,
            "price_display": format_inr(self.price_paise),
            "image_url": self.image_url,
            "is_veg": self.is_veg,
            "is_bestseller": self.is_bestseller,
            "is_available": self.is_available,
            "prep_time_mins": self.prep_time_mins,
            "has_addons": bool(self.addon_groups),
        }
        if include_addons:
            data["addon_groups"] = [g.to_dict() for g in self.addon_groups]
        return data


class DishAddonGroup(db.Model):
    __tablename__ = "dish_addon_groups"

    id = db.Column(db.Integer, primary_key=True)
    dish_id = db.Column(db.Integer, db.ForeignKey("dishes.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    is_required = db.Column(db.Boolean, nullable=False, default=False)
    min_select = db.Column(db.Integer, nullable=False, default=0)
    max_select = db.Column(db.Integer, nullable=False, default=3)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    dish = db.relationship("Dish", back_populates="addon_groups")
    addons = db.relationship("DishAddon", back_populates="group", cascade="all, delete-orphan", order_by="DishAddon.sort_order, DishAddon.id")

    def to_dict(self):
        return {
            "id": self.id,
            "dish_id": self.dish_id,
            "name": self.name,
            "is_required": self.is_required,
            "min_select": self.min_select,
            "max_select": self.max_select,
            "addons": [a.to_dict() for a in self.addons if a.is_available],
        }


class DishAddon(db.Model):
    __tablename__ = "dish_addons"
    __table_args__ = (
        db.CheckConstraint("price_paise >= 0", name="ck_dish_addons_price_nonneg"),
    )

    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("dish_addon_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    price_paise = db.Column(db.Integer, nullable=False, default=0)
    is_veg = db.Column(db.Boolean, nullable=False, default=True)
    is_available = db.Column(db.Boolean, nullable=False, default=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    group = db.relationship("DishAddonGroup", back_populates="addons")

    def to_dict(self):
        return {
            "id": self.id,
            "group_id": self.group_id,
            "name": self.name,
            "price_paise": self.price_paise,
            "price_display": "Free" if self.price_paise == 0 else f"+{format_inr(self.price_paise)}",
            "is_veg": self.is_veg,
            "is_available": self.is_available,
        }
