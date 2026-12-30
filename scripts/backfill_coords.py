import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app
from app.extensions import db
from app.models import Address, Restaurant
from app.services import geo_service


def backfill():
    app = create_app()
    with app.app_context():
        r_count = 0
        for r in Restaurant.query.order_by(Restaurant.id).all():
            if r.latitude is None or r.longitude is None:
                lat, lng = geo_service.coords_for_area(r.area, r.id)
                r.latitude = lat
                r.longitude = lng
                r_count += 1
        a_count = 0
        for a in Address.query.order_by(Address.id).all():
            if a.latitude is None or a.longitude is None:
                lat, lng = geo_service.coords_for_area(a.line2 or a.city, a.id + 500)
                a.latitude = lat
                a.longitude = lng
                a_count += 1
        db.session.commit()
        print(f"Backfilled coordinates: {r_count} restaurants, {a_count} addresses.")


if __name__ == "__main__":
    backfill()
