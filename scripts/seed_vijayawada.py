"""Idempotent seed script adding 18 Vijayawada restaurants, dishes, add-ons, and coordinates."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.extensions import db
from app.models import Category, Dish, DishAddon, DishAddonGroup, Restaurant
from app.services import geo_service
from app.utils.formatting import slugify


VIJAYAWADA_KITCHENS = [
    ("Bezawada Spice Kitchen", "Andhra, Biryani", "Benz Circle", False, True, 26, 2000, 14900, 55000, "/static/images/dishes/hyderabadi-chicken-biryani.jpg", "Fiery Guntur chilli curries, aromatic dum biryani, and classic Andhra meals."),
    ("Benz Circle Biryani House", "Biryani, Kebabs", "Benz Circle", False, True, 24, 0, 19900, 60000, "/static/images/dishes/mutton-biryani.jpg", "Wood-fired handi dum biryani and pepper-roasted starters near Benz Circle."),
    ("MG Road Tiffin Centre", "South Indian, Breakfast", "MG Road (VJA)", True, True, 18, 1500, 9900, 26000, "/static/images/dishes/masala-dosa.jpg", "Ghee roast dosas, crisp vada, fluffy idlis, and fresh ginger chutney."),
    ("Labbipet Bawarchi", "North Indian, Tandoor", "Labbipet", False, False, 28, 2500, 19900, 68000, "/static/images/dishes/butter-chicken.jpg", "Smoky tandoor kebabs, velvety makhani gravies, and blistered garlic naan."),
    ("Durga Veg Bhoj", "South Indian, Andhra", "Governorpet", True, True, 22, 0, 12900, 32000, "/static/images/dishes/uttapam.jpg", "Homestyle vegetarian Andhra thalis, crisp uttapam, and filter coffee."),
    ("Krishna River Grills", "Kebabs, North Indian", "Suryaraopet", False, True, 30, 2500, 22900, 75000, "/static/images/dishes/tandoori-chicken.jpg", "Charcoal-grilled platters, seekh kebabs, and rich Mughlai curries."),
    ("Patamata Wok Co.", "Chinese, Asian", "Patamata", False, False, 25, 2000, 14900, 48000, "/static/images/dishes/manchurian.jpg", "High-flame fried rice, crispy veg momos, and glossy Manchurian bowls."),
    ("Poranki Pizza Oven", "Italian, Pizza", "Poranki", True, False, 29, 2500, 19900, 62000, "/static/images/dishes/margherita-pizza.jpg", "Stone-baked hand-stretched pizzas and creamy penne pasta."),
    ("Governorpet Chaat Gali", "Street Food, Snacks", "Governorpet", True, False, 19, 1000, 9900, 24000, "/static/images/dishes/pani-puri.jpg", "Crisp pani puri, tangy samosa chaat, buttered pav bhaji, and tikki."),
    ("Autonagar Burger Lab", "Burgers, Fast Food", "Autonagar", False, False, 22, 2000, 14900, 42000, "/static/images/dishes/smash-burger.jpg", "Smashed patties, toasted brioche buns, crisp fries, and thick cold coffee."),
    ("Godavari Ruchulu", "Andhra, Coastal", "Mogalrajapuram", False, True, 27, 2000, 17900, 64000, "/static/images/dishes/fish-curry.jpg", "Tamarind fish pulusu, spiced mutton roast, and steaming jeera rice."),
    ("Bhavanipuram Dosa Corner", "South Indian, Veg", "Bhavanipuram", True, False, 17, 1000, 9900, 22000, "/static/images/dishes/idli-sambar.jpg", "Quick tiffins, sambar vada, onion uttapam, and hot masala chai."),
    ("Gunadala Sweet House", "Desserts, Bakery", "Gunadala", True, True, 21, 1500, 12900, 35000, "/static/images/dishes/gulab-jamun.jpg", "Warm gulab jamun, saffron rasmalai, walnut brownies, and mango lassi."),
    ("Amaravati Flame Kitchen", "North Indian, Biryani", "Mogalrajapuram", False, False, 28, 2500, 17900, 65000, "/static/images/dishes/rogan-josh.jpg", "Slow-braised curries, fragrant pulao, and clay-oven breads."),
    ("Suryaraopet Pure Veg", "North Indian, South Indian", "Suryaraopet", True, False, 23, 0, 14900, 38000, "/static/images/dishes/dal-makhani.jpg", "Creamy dal makhani, palak paneer, crisp parathas, and veg biryani."),
    ("Labbipet Rolls & Wraps", "Street Food, Rolls", "Labbipet", False, False, 20, 1500, 12900, 34000, "/static/images/dishes/kathi-roll.jpg", "Flaky paratha kathi rolls, tikka wraps, fries, and chilled drinks."),
    ("Patamata Cafe & Bakes", "Desserts, Beverages", "Patamata", True, False, 18, 1500, 9900, 32000, "/static/images/dishes/chocolate-cake.jpg", "Rich chocolate cake, fudge brownies, cold coffee, and filter brews."),
    ("NTR Circle Kitchen", "Andhra, Chinese", "MG Road (VJA)", False, True, 24, 0, 14900, 52000, "/static/images/dishes/chicken-tikka.jpg", "Crowd-favourite spicy starters, fried rice, rolls, and biryanis."),
]


DISH_POOL = {
    "Andhra": [
        ("Guntur Chicken Biryani", 27900, False, "/static/images/dishes/hyderabadi-chicken-biryani.jpg", "Spice-forward Andhra dum biryani finished with fried onions and ghee."),
        ("Vijayawada Boneless Biryani", 29900, False, "/static/images/dishes/mutton-biryani.jpg", "Signature spicy boneless chicken roast layered over saffron rice."),
        ("Andhra Pepper Roast", 25900, False, "/static/images/dishes/chicken-tikka.jpg", "Tossed with crushed black pepper, curry leaves, and roasted garlic."),
        ("Godavari Fish Curry", 31900, False, "/static/images/dishes/fish-curry.jpg", "Tangy tamarind gravy simmered with coastal spices."),
        ("Spicy Veg Biryani", 22900, True, "/static/images/dishes/vegetable-biryani.jpg", "Mixed vegetables slow-cooked with mint, whole spices, and basmati."),
        ("Jeera Rice Bowl", 15900, True, "/static/images/dishes/jeera-rice.jpg", "Fluffy cumin-tempered basmati rice served warm."),
        ("Dal Tadka Fry", 18900, True, "/static/images/dishes/dal-makhani.jpg", "Slow-simmered lentils finished with ghee and garlic tempering."),
        ("Crispy Aloo Tikki", 13900, True, "/static/images/dishes/aloo-tikki.jpg", "Golden spiced potato cutlets with mint dip."),
        ("Butter Naan Basket", 11900, True, "/static/images/dishes/butter-naan.jpg", "Soft clay-oven breads brushed with salted butter."),
        ("Garlic Naan", 8900, True, "/static/images/dishes/garlic-naan.jpg", "Charred naan topped with roasted garlic and coriander."),
        ("Mango Lassi", 11900, True, "/static/images/dishes/mango-lassi.jpg", "Chilled yogurt blended with sweet ripe mango."),
        ("Gulab Jamun (2 pcs)", 10900, True, "/static/images/dishes/gulab-jamun.jpg", "Warm golden khoya dumplings soaked in cardamom syrup."),
    ],
    "South Indian": [
        ("Ghee Masala Dosa", 13900, True, "/static/images/dishes/masala-dosa.jpg", "Crisp golden crepe stuffed with spiced potato and served with chutneys."),
        ("Idli Sambar (3 pcs)", 9900, True, "/static/images/dishes/idli-sambar.jpg", "Steamed fluffy rice cakes with piping hot lentil sambar."),
        ("Medu Vada Sambar", 10900, True, "/static/images/dishes/vada-sambar.jpg", "Crunchy lentil fritters dunked in spiced sambar."),
        ("Onion Tomato Uttapam", 12900, True, "/static/images/dishes/uttapam.jpg", "Thick griddle pancake topped with onions, chillies, and coriander."),
        ("Filter Coffee", 7900, True, "/static/images/dishes/filter-coffee.jpg", "Strong brass-tumbler South Indian decoction coffee."),
        ("Masala Chai", 5900, True, "/static/images/dishes/masala-chai.jpg", "Freshly brewed ginger-cardamom spiced tea."),
        ("Veg Dum Biryani", 19900, True, "/static/images/dishes/vegetable-biryani.jpg", "Mildly spiced herb and vegetable rice served with raita."),
        ("Chole Bhature Plate", 16900, True, "/static/images/dishes/chole-bhature.jpg", "Puffed golden bhature paired with spiced chickpea curry."),
        ("Aloo Paratha Curd", 14900, True, "/static/images/dishes/aloo-paratha.jpg", "Whole-wheat flatbread stuffed with seasoned potatoes."),
        ("Rasmalai Cup", 11900, True, "/static/images/dishes/rasmalai.jpg", "Soft paneer discs steeped in saffron-pistachio milk."),
        ("Samosa Chaat", 11900, True, "/static/images/dishes/samosa-chaat.jpg", "Crisp samosa topped with curd, tamarind, and mint chutney."),
        ("Cold Coffee", 12900, True, "/static/images/dishes/cold-coffee.jpg", "Chilled whipped coffee topped with cocoa dust."),
    ],
    "General": [
        ("Butter Chicken Bowl", 29900, False, "/static/images/dishes/butter-chicken.jpg", "Charred chicken simmered in rich tomato-cashew butter gravy."),
        ("Paneer Tikka Platter", 25900, True, "/static/images/dishes/paneer-tikka.jpg", "Marinated cottage cheese cubes grilled with peppers and onions."),
        ("Hyderabadi Chicken Biryani", 27900, False, "/static/images/dishes/hyderabadi-chicken-biryani.jpg", "Long-grain basmati sealed over spiced chicken and mint."),
        ("Mutton Dum Biryani", 34900, False, "/static/images/dishes/mutton-biryani.jpg", "Tender goat pieces slow-cooked with saffron rice."),
        ("Crispy Veg Manchurian", 19900, True, "/static/images/dishes/manchurian.jpg", "Golden veg dumplings tossed in spicy garlic-soy glaze."),
        ("Wok Fried Rice", 18900, True, "/static/images/dishes/fried-rice.jpg", "Smoky basmati tossed with peppers, scallions, and soy."),
        ("Steamed Veg Momos", 15900, True, "/static/images/dishes/veg-momos.jpg", "Delicate dumplings served with fiery red chilli chutney."),
        ("Margherita Pizza", 26900, True, "/static/images/dishes/margherita-pizza.jpg", "San Marzano-style tomato sauce, mozzarella, and fresh basil."),
        ("Smash Burger Combo", 22900, False, "/static/images/dishes/smash-burger.jpg", "Juicy seared patty, melted cheese, and toasted bun."),
        ("Salted French Fries", 11900, True, "/static/images/dishes/french-fries.jpg", "Crisp double-fried golden potato batons."),
        ("Chocolate Fudge Brownie", 14900, True, "/static/images/dishes/chocolate-brownie.jpg", "Warm dark chocolate square with crisp edges."),
        ("Classic Kathi Roll", 17900, False, "/static/images/dishes/kathi-roll.jpg", "Smoky tikka wrapped inside flaky griddled paratha."),
    ],
}


def pick_dishes(cuisine: str, is_pure_veg: bool):
    if "South Indian" in cuisine and is_pure_veg:
        pool = DISH_POOL["South Indian"]
    elif "Andhra" in cuisine or "Biryani" in cuisine:
        pool = DISH_POOL["Andhra"]
    else:
        pool = DISH_POOL["General"]
    if is_pure_veg:
        veg_only = [d for d in pool if d[2]]
        extras = [d for d in DISH_POOL["South Indian"] + DISH_POOL["General"] if d[2]]
        seen = {d[0] for d in veg_only}
        for ex in extras:
            if len(veg_only) >= 12:
                break
            if ex[0] not in seen:
                veg_only.append(ex)
                seen.add(ex[0])
        return veg_only[:12]
    return pool[:12]


def run():
    app = create_app()
    added_r = 0
    added_d = 0
    added_a = 0
    with app.app_context():
        for idx, (name, cuisine, area, is_pure_veg, is_featured, dtime, dfee, min_ord, avg_two, cover, desc) in enumerate(VIJAYAWADA_KITCHENS, start=1):
            slug = slugify(name)
            rest = Restaurant.query.filter_by(slug=slug).first()
            lat, lng = geo_service.coords_for_area(area, 200 + idx)
            if rest is None:
                rest = Restaurant(
                    name=name,
                    slug=slug,
                    description=desc,
                    cuisine=cuisine,
                    area=area.replace(" (VJA)", ""),
                    city="Vijayawada",
                    cover_image=cover,
                    logo_image=cover,
                    delivery_time_mins=dtime,
                    delivery_fee_paise=dfee,
                    min_order_paise=min_ord,
                    avg_for_two_paise=avg_two,
                    opening_time="08:00" if "Breakfast" in cuisine or "South Indian" in cuisine else "11:00",
                    closing_time="23:00",
                    is_open=True,
                    is_pure_veg=is_pure_veg,
                    is_featured=is_featured,
                    is_active=True,
                    latitude=lat,
                    longitude=lng,
                )
                db.session.add(rest)
                db.session.flush()
                added_r += 1
            else:
                if rest.city != "Vijayawada" or rest.latitude is None:
                    rest.city = "Vijayawada"
                    rest.latitude = lat
                    rest.longitude = lng

            cat_main = Category.query.filter_by(restaurant_id=rest.id, slug="signature").first()
            if cat_main is None:
                cat_main = Category(restaurant_id=rest.id, name="Signatures", slug="signature", description="House favourites", sort_order=1)
                db.session.add(cat_main)
                db.session.flush()
            cat_sides = Category.query.filter_by(restaurant_id=rest.id, slug="sides-drinks").first()
            if cat_sides is None:
                cat_sides = Category(restaurant_id=rest.id, name="Sides & Drinks", slug="sides-drinks", description="Breads, desserts, and drinks", sort_order=2)
                db.session.add(cat_sides)
                db.session.flush()

            dishes = pick_dishes(cuisine, is_pure_veg)
            for d_idx, (d_name, price, is_veg, img, d_desc) in enumerate(dishes):
                d_slug = slugify(d_name)
                if Dish.query.filter_by(restaurant_id=rest.id, slug=d_slug).first():
                    continue
                dish = Dish(
                    restaurant_id=rest.id,
                    category_id=cat_main.id if d_idx < 8 else cat_sides.id,
                    name=d_name,
                    slug=d_slug,
                    description=d_desc,
                    price_paise=price,
                    image_url=img,
                    is_veg=is_veg,
                    is_bestseller=(d_idx < 3),
                    is_available=True,
                    prep_time_mins=max(12, dtime - 8),
                    sort_order=d_idx + 1,
                )
                db.session.add(dish)
                db.session.flush()
                added_d += 1
                if d_idx < 3:
                    grp = DishAddonGroup(
                        dish_id=dish.id,
                        name="Spice Level",
                        is_required=True,
                        min_select=1,
                        max_select=1,
                        sort_order=1,
                    )
                    db.session.add(grp)
                    db.session.flush()
                    for s_idx, (lbl, extra) in enumerate([("Mild", 0), ("Medium (Recommended)", 0), ("Guntur Extra Spicy", 1500)]):
                        db.session.add(
                            DishAddon(group_id=grp.id, name=lbl, price_paise=extra, is_veg=True, is_available=True, sort_order=s_idx + 1)
                        )
                        added_a += 1

        db.session.commit()
        vja_total = Restaurant.query.filter_by(city="Vijayawada").count()
        all_r = Restaurant.query.count()
        all_d = Dish.query.count()
        print(f"Vijayawada seed complete: +{added_r} restaurants, +{added_d} dishes, +{added_a} add-ons. Vijayawada={vja_total} | Total={all_r} restaurants, {all_d} dishes.")


if __name__ == "__main__":
    run()
