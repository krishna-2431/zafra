from app.extensions import db
from app.utils.formatting import utcnow


class Favourite(db.Model):
    __tablename__ = "favourites"
    __table_args__ = (
        db.UniqueConstraint("user_id", "restaurant_id", name="uq_favourite_user_restaurant"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="favourites")
    restaurant = db.relationship("Restaurant", back_populates="favourites")


class Rating(db.Model):
    __tablename__ = "ratings"
    __table_args__ = (
        db.CheckConstraint("score >= 1 AND score <= 5", name="ck_ratings_score_range"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    score = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="ratings")
    restaurant = db.relationship("Restaurant", back_populates="ratings")
    order = db.relationship("Order", back_populates="rating")

    def to_dict(self):
        return {
            "id": self.id,
            "user_name": self.user.name if self.user else "Customer",
            "restaurant_id": self.restaurant_id,
            "order_id": self.order_id,
            "score": self.score,
            "comment": self.comment,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class SupportTicket(db.Model):
    __tablename__ = "support_tickets"

    id = db.Column(db.Integer, primary_key=True)
    ticket_number = db.Column(db.String(32), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    subject = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(40), nullable=False, default="order")
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(24), nullable=False, default="open")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="tickets")
    order = db.relationship("Order")

    def to_dict(self):
        return {
            "id": self.id,
            "ticket_number": self.ticket_number,
            "order_id": self.order_id,
            "subject": self.subject,
            "category": self.category,
            "message": self.message,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
