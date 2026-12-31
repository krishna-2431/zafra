from flask import Blueprint, abort, current_app, render_template, request, session
from flask_login import current_user
from app.models import Coupon, Favourite, Rating, Restaurant
from app.services import restaurant_service

bp = Blueprint("restaurants", __name__, url_prefix="/restaurants")


@bp.get("")
def list_restaurants():
    page = request.args.get("page", 1, type=int) or 1
    sel_loc = session.get("selected_location") or {}
    raw_city = request.args.get("city")
    city_filter = raw_city if raw_city is not None else sel_loc.get("city", "")
    available_cities = restaurant_service.list_cities()
    # If the selected city has no restaurants yet (e.g. a brand new city via GPS), show all cities cleanly.
    if city_filter and city_filter.lower() != "all" and not any(c.lower() == city_filter.lower() for c in available_cities):
        city_filter = "all"

    params = {
        "q": request.args.get("q", ""),
        "city": city_filter,
        "cuisine": request.args.get("cuisine", ""),
        "diet": request.args.get("diet", "all"),
        "price": request.args.get("price", ""),
        "min_rating": request.args.get("min_rating", ""),
        "max_time": request.args.get("max_time", ""),
        "sort": request.args.get("sort", "popular"),
    }
    result = restaurant_service.query_restaurants(params, user=current_user, page=page, per_page=12)
    return render_template(
        "restaurants/list.html",
        restaurants=result["restaurants"],
        pagination=result["pagination"],
        cuisines=restaurant_service.list_cuisines(),
        cities=available_cities,
        filters=params,
        ola_maps_api_key=current_app.config.get("OLA_MAPS_API_KEY", ""),
    )


def _render_restaurant(restaurant_id: int, focus_menu: bool = False):
    restaurant = Restaurant.query.filter_by(id=restaurant_id, is_active=True).first()
    if restaurant is None:
        abort(404)
    diet = request.args.get("diet", "all")
    q = request.args.get("q", "")
    sections = restaurant_service.get_restaurant_menu_payload(restaurant, diet=diet, q=q)
    is_fav = False
    if current_user.is_authenticated:
        is_fav = (
            Favourite.query.filter_by(user_id=current_user.id, restaurant_id=restaurant.id).first()
            is not None
        )
    reviews = (
        Rating.query.filter_by(restaurant_id=restaurant.id)
        .order_by(Rating.created_at.desc())
        .limit(10)
        .all()
    )
    coupons = (
        Coupon.query.filter(
            Coupon.is_active.is_(True),
            (Coupon.restaurant_id.is_(None)) | (Coupon.restaurant_id == restaurant.id),
        )
        .order_by(Coupon.min_order_paise.asc())
        .limit(3)
        .all()
    )
    return render_template(
        "restaurants/detail.html",
        restaurant=restaurant.to_dict(is_favourited=is_fav),
        sections=sections,
        diet=diet,
        query=q,
        reviews=[r.to_dict() for r in reviews],
        coupons=[c.to_dict() for c in coupons],
        focus_menu=focus_menu,
    )


@bp.get("/<int:restaurant_id>")
def restaurant_detail(restaurant_id: int):
    return _render_restaurant(restaurant_id, focus_menu=False)


@bp.get("/<int:restaurant_id>/menu")
def restaurant_menu(restaurant_id: int):
    return _render_restaurant(restaurant_id, focus_menu=True)
