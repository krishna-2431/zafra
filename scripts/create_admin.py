import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from werkzeug.security import generate_password_hash
from app import create_app
from app.extensions import db
from app.models import User


def ensure_admin():
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    name = os.getenv("ADMIN_NAME", "Site Admin").strip() or "Site Admin"
    if not email or not password or len(password) < 10:
        raise SystemExit("Set ADMIN_EMAIL and ADMIN_PASSWORD (min 10 chars) in .env first.")

    app = create_app()
    with app.app_context():
        user = User.query.filter_by(email=email).first()
        if user is None:
            user = User(
                name=name,
                email=email,
                password_hash=generate_password_hash(password),
                role="admin",
                is_active_account=True,
            )
            db.session.add(user)
            action = "Created"
        else:
            user.role = "admin"
            user.password_hash = generate_password_hash(password)
            user.is_active_account = True
            action = "Updated"
        db.session.commit()
        print(f"{action} private admin account: {user.email}")


if __name__ == "__main__":
    ensure_admin()
