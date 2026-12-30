from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from app.models import Category, Dish, Order
from app.services import order_service, owner_service
from app.utils.decorators import owner_required

bp = Blueprint("owner", __name__, url_prefix="/owner")


@bp.get("/dashboard")
@owner_required
def dashboard():
    restaurant = owner_service.get_owner_restaurant(current_user)
    if restaurant is None:
        abort(403)
    metrics = owner_service.get_dashboard_metrics(restaurant)
    return render_template("owner/dashboard.html", metrics=metrics, restaurant=restaurant)


@bp.get("/menu")
@owner_required
def menu():
    restaurant = owner_service.get_owner_restaurant(current_user)
    if restaurant is None:
        abort(403)
    cat_filter = request.args.get("category", type=int)
    categories = Category.query.filter_by(restaurant_id=restaurant.id).order_by(Category.sort_order, Category.id).all()
    q = Dish.query.filter_by(restaurant_id=restaurant.id)
    if cat_filter:
        q = q.filter_by(category_id=cat_filter)
    dishes = q.order_by(Dish.category_id, Dish.sort_order, Dish.id).all()
    return render_template(
        "owner/menu.html",
        restaurant=restaurant,
        categories=categories,
        dishes=[d.to_dict(include_addons=True) for d in dishes],
        cat_filter=cat_filter,
    )


@bp.route("/menu/add", methods=["GET", "POST"])
@owner_required
def add_dish():
    restaurant = owner_service.get_owner_restaurant(current_user)
    if restaurant is None:
        abort(403)
    categories = Category.query.filter_by(restaurant_id=restaurant.id).order_by(Category.sort_order, Category.id).all()
    errors = {}
    if request.method == "POST":
        payload = {
            "name": request.form.get("name", ""),
            "category_id": request.form.get("category_id"),
            "new_category_name": request.form.get("new_category_name", ""),
            "price_rupees": request.form.get("price_rupees", ""),
            "description": request.form.get("description", ""),
            "image_url": request.form.get("image_url", ""),
            "is_veg": bool(request.form.get("is_veg")),
            "is_bestseller": bool(request.form.get("is_bestseller")),
            "is_available": bool(request.form.get("is_available")),
            "prep_time_mins": request.form.get("prep_time_mins", 20),
        }
        try:
            owner_service.create_dish(restaurant, payload)
            flash("Dish added to menu.", "success")
            return redirect(url_for("owner.menu"))
        except owner_service.OwnerError as err:
            errors = err.fields or {"_form": err.message}
    return render_template(
        "owner/dish_form.html",
        restaurant=restaurant,
        categories=categories,
        dish=None,
        errors=errors,
        preset_images=[
            "/static/images/dishes/butter-chicken.jpg",
            "/static/images/dishes/paneer-tikka.jpg",
            "/static/images/dishes/hyderabadi-chicken-biryani.jpg",
            "/static/images/dishes/masala-dosa.jpg",
            "/static/images/dishes/margherita-pizza.jpg",
            "/static/images/dishes/smash-burger.jpg",
            "/static/images/dishes/manchurian.jpg",
            "/static/images/dishes/chocolate-brownie.jpg",
        ],
    )


@bp.route("/menu/<int:dish_id>/edit", methods=["GET", "POST"])
@owner_required
def edit_dish(dish_id: int):
    restaurant = owner_service.get_owner_restaurant(current_user)
    if restaurant is None:
        abort(403)
    dish = Dish.query.filter_by(id=dish_id, restaurant_id=restaurant.id).first()
    if dish is None:
        abort(404)
    categories = Category.query.filter_by(restaurant_id=restaurant.id).order_by(Category.sort_order, Category.id).all()
    errors = {}
    if request.method == "POST":
        action = request.form.get("action", "update")
        try:
            if action == "add_addon":
                owner_service.add_addon_to_dish(
                    restaurant,
                    dish.id,
                    {
                        "group_name": request.form.get("group_name", ""),
                        "addon_name": request.form.get("addon_name", ""),
                        "price_rupees": request.form.get("addon_price_rupees", "0"),
                        "is_required": bool(request.form.get("is_required")),
                        "is_veg": bool(request.form.get("addon_is_veg")),
                    },
                )
                flash("Add-on option saved.", "success")
                return redirect(url_for("owner.edit_dish", dish_id=dish.id))
            else:
                owner_service.update_dish(
                    restaurant,
                    dish.id,
                    {
                        "name": request.form.get("name", ""),
                        "category_id": request.form.get("category_id"),
                        "price_rupees": request.form.get("price_rupees", ""),
                        "description": request.form.get("description", ""),
                        "image_url": request.form.get("image_url", ""),
                        "is_veg": bool(request.form.get("is_veg")),
                        "is_bestseller": bool(request.form.get("is_bestseller")),
                        "is_available": bool(request.form.get("is_available")),
                        "prep_time_mins": request.form.get("prep_time_mins", 20),
                    },
                )
                flash("Dish updated.", "success")
                return redirect(url_for("owner.menu"))
        except owner_service.OwnerError as err:
            errors = err.fields or {"_form": err.message}

    return render_template(
        "owner/dish_form.html",
        restaurant=restaurant,
        categories=categories,
        dish=dish,
        errors=errors,
        preset_images=[
            "/static/images/dishes/butter-chicken.jpg",
            "/static/images/dishes/paneer-tikka.jpg",
            "/static/images/dishes/hyderabadi-chicken-biryani.jpg",
            "/static/images/dishes/masala-dosa.jpg",
            "/static/images/dishes/margherita-pizza.jpg",
            "/static/images/dishes/smash-burger.jpg",
            "/static/images/dishes/manchurian.jpg",
            "/static/images/dishes/chocolate-brownie.jpg",
        ],
    )


@bp.get("/orders")
@owner_required
def orders():
    restaurant = owner_service.get_owner_restaurant(current_user)
    if restaurant is None:
        abort(403)
    status_filter = request.args.get("status", "all").strip().lower()
    query = Order.query.filter_by(restaurant_id=restaurant.id)
    if status_filter and status_filter != "all":
        query = query.filter_by(status=status_filter)
    order_list = query.order_by(Order.created_at.desc(), Order.id.desc()).all()
    return render_template(
        "owner/orders.html",
        restaurant=restaurant,
        orders=[o.to_dict() for o in order_list],
        status_filter=status_filter,
    )


@bp.get("/orders/<int:order_id>")
@owner_required
def order_detail(order_id: int):
    restaurant = owner_service.get_owner_restaurant(current_user)
    if restaurant is None:
        abort(403)
    order = Order.query.filter_by(id=order_id, restaurant_id=restaurant.id).first()
    if order is None:
        abort(404)
    allowed_next = sorted(order_service.VALID_TRANSITIONS.get(order.status, set()))
    from app.realtime import get_order_geo_context
    return render_template(
        "owner/order_detail.html",
        restaurant=restaurant,
        order=order.to_dict(include_history=True, include_rider_pin=True),
        geo=get_order_geo_context(order),
        allowed_next=allowed_next,
    )
