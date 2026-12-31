from sqlalchemy import func, or_
from app.extensions import db
from app.models import Category, Dish, Favourite, Rating, Restaurant
from app.utils.formatting import clean_text, parse_int


def get_user_favourite_ids(user) -> set[int]:
    if not user or not getattr(user, "is_authenticated", False):
        return set()
    rows = Favourite.query.filter_by(user_id=user.id).all()
    return {row.restaurant_id for row in rows}


def list_cuisines() -> list[str]:
    rows = (
        db.session.query(Restaurant.cuisine)
        .filter(Restaurant.is_active.is_(True))
        .distinct()
        .all()
    )
    cuisines = set()
    for (raw,) in rows:
        for part in raw.split(","):
            name = part.strip()
            if name:
                cuisines.add(name)
    return sorted(cuisines)


def list_cities() -> list[str]:
    rows = (
        db.session.query(Restaurant.city)
        .filter(Restaurant.is_active.is_(True))
        .distinct()
        .order_by(Restaurant.city)
        .all()
    )
    return [c for (c,) in rows if c]


def query_restaurants(params: dict, user=None, page: int = 1, per_page: int = 12) -> dict:
    q = clean_text(params.get("q", ""), 100)
    city = clean_text(params.get("city", ""), 80)
    cuisine = clean_text(params.get("cuisine", ""), 60)
    diet = clean_text(params.get("diet", "all"), 20).lower()
    price_band = clean_text(params.get("price", ""), 20).lower()
    min_rating = params.get("min_rating")
    max_time = parse_int(params.get("max_time"), 5, 180)
    sort = clean_text(params.get("sort", "popular"), 30).lower()

    query = Restaurant.query.filter(Restaurant.is_active.is_(True))

    if city and city.lower() != "all":
        query = query.filter(Restaurant.city.ilike(city))

    if q:
        pattern = f"%{q}%"
        dish_rest_ids = (
            db.session.query(Dish.restaurant_id)
            .filter(Dish.is_available.is_(True), Dish.name.ilike(pattern))
            .distinct()
        )
        query = query.filter(
            or_(
                Restaurant.name.ilike(pattern),
                Restaurant.cuisine.ilike(pattern),
                Restaurant.area.ilike(pattern),
                Restaurant.description.ilike(pattern),
                Restaurant.id.in_(dish_rest_ids),
            )
        )

    if cuisine and cuisine.lower() != "all":
        query = query.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))

    if diet == "veg":
        query = query.filter(Restaurant.is_pure_veg.is_(True))
    elif diet == "nonveg":
        query = query.filter(Restaurant.is_pure_veg.is_(False))

    if price_band == "budget":
        query = query.filter(Restaurant.avg_for_two_paise <= 40000)
    elif price_band == "mid":
        query = query.filter(Restaurant.avg_for_two_paise.between(40001, 70000))
    elif price_band == "premium":
        query = query.filter(Restaurant.avg_for_two_paise > 70000)

    if min_rating:
        try:
            r_val = float(min_rating)
            if 1.0 <= r_val <= 5.0:
                query = query.filter(Restaurant.avg_rating.isnot(None), Restaurant.avg_rating >= r_val)
        except ValueError:
            pass

    if max_time is not None:
        query = query.filter(Restaurant.delivery_time_mins <= max_time)

    if sort == "rating":
        query = query.order_by(Restaurant.avg_rating.desc().nullslast(), Restaurant.rating_count.desc(), Restaurant.name)
    elif sort == "delivery_time":
        query = query.order_by(Restaurant.delivery_time_mins.asc(), Restaurant.name)
    elif sort == "price_low":
        query = query.order_by(Restaurant.avg_for_two_paise.asc(), Restaurant.name)
    elif sort == "price_high":
        query = query.order_by(Restaurant.avg_for_two_paise.desc(), Restaurant.name)
    else:
        query = query.order_by(Restaurant.is_featured.desc(), Restaurant.rating_count.desc(), Restaurant.name)

    pagination = query.paginate(page=max(1, page), per_page=max(1, min(per_page, 48)), error_out=False)
    fav_ids = get_user_favourite_ids(user)
    return {
        "restaurants": [r.to_dict(is_favourited=(r.id in fav_ids)) for r in pagination.items],
        "pagination": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
        },
    }


def search_catalog(params: dict, user=None, page: int = 1, per_page: int = 12) -> dict:
    rest_result = query_restaurants(params, user=user, page=page, per_page=per_page)
    q = clean_text(params.get("q", ""), 100)
    diet = clean_text(params.get("diet", "all"), 20).lower()
    dish_query = (
        Dish.query.join(Restaurant)
        .filter(Dish.is_available.is_(True), Restaurant.is_active.is_(True))
    )
    if q:
        pattern = f"%{q}%"
        dish_query = dish_query.filter(
            or_(
                Dish.name.ilike(pattern),
                Dish.description.ilike(pattern),
                Restaurant.name.ilike(pattern),
                Restaurant.cuisine.ilike(pattern),
            )
        )
    if diet == "veg":
        dish_query = dish_query.filter(Dish.is_veg.is_(True))
    elif diet == "nonveg":
        dish_query = dish_query.filter(Dish.is_veg.is_(False))

    dishes = dish_query.order_by(Dish.is_bestseller.desc(), Dish.price_paise.asc()).limit(24).all()
    return {
        **rest_result,
        "dishes": [d.to_dict() for d in dishes],
        "query": q,
    }


def get_restaurant_menu_payload(
    restaurant: Restaurant,
    diet: str = "all",
    q: str = "",
    include_unavailable: bool = False,
) -> list[dict]:
    categories = (
        Category.query.filter_by(restaurant_id=restaurant.id)
        .order_by(Category.sort_order, Category.id)
        .all()
    )
    dish_query = Dish.query.filter_by(restaurant_id=restaurant.id)
    if not include_unavailable:
        dish_query = dish_query.filter(Dish.is_available.is_(True))

    diet_clean = (diet or "all").lower()
    if diet_clean == "veg":
        dish_query = dish_query.filter(Dish.is_veg.is_(True))
    elif diet_clean == "nonveg":
        dish_query = dish_query.filter(Dish.is_veg.is_(False))

    search = clean_text(q, 80)
    if search:
        pattern = f"%{search}%"
        dish_query = dish_query.filter(or_(Dish.name.ilike(pattern), Dish.description.ilike(pattern)))

    dishes = dish_query.order_by(Dish.sort_order, Dish.id).all()
    grouped: dict[int, list[dict]] = {}
    for dish in dishes:
        grouped.setdefault(dish.category_id, []).append(dish.to_dict(include_addons=True))

    sections = []
    for cat in categories:
        cat_dishes = grouped.get(cat.id)
        if not cat_dishes and not include_unavailable:
            continue
        sections.append(
            {
                **cat.to_dict(),
                "dish_count": len(cat_dishes or []),
                "dishes": cat_dishes or [],
            }
        )
    return sections


def recompute_restaurant_rating(restaurant_id: int) -> None:
    avg_val, count_val = (
        db.session.query(func.avg(Rating.score), func.count(Rating.id))
        .filter(Rating.restaurant_id == restaurant_id)
        .first()
    )
    restaurant = db.session.get(Restaurant, restaurant_id)
    if restaurant is None:
        return
    restaurant.avg_rating = round(float(avg_val), 2) if avg_val is not None else None
    restaurant.rating_count = int(count_val or 0)
    db.session.commit()
