import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from werkzeug.security import generate_password_hash
from app import create_app
from app.extensions import db
from app.models import (
    Address,
    Category,
    Coupon,
    CustomerProfile,
    Dish,
    DishAddon,
    DishAddonGroup,
    Favourite,
    Order,
    OrderItem,
    OrderItemAddon,
    OrderStatusHistory,
    Payment,
    Rating,
    Restaurant,
    RestaurantOwner,
    SupportTicket,
    User,
)
from app.services import restaurant_service
from app.utils.formatting import slugify, utcnow

IMG = "/static/images/dishes/"

RESTAURANT_SPECS = [
    {
        "name": "Bhatti 14",
        "cuisine": "North Indian, Tandoor",
        "area": "Indiranagar",
        "description": "Coal-pit kebabs, tin-lined brass handi curries, and blistered garlic naan.",
        "cover_image": IMG + "butter-chicken.jpg",
        "delivery_time_mins": 28,
        "delivery_fee_paise": 0,
        "min_order_paise": 14900,
        "avg_for_two_paise": 65000,
        "is_pure_veg": False,
        "is_featured": True,
        "categories": [
            ("Starters", [
                ("Hara Bhara Kebab", "Spinach, green pea, and roasted chana medallions.", 22000, True, True, True, "hara-bhara-kebab.jpg"),
                ("Tandoori Chicken Half", "Overnight hung-curd marinade roasted over charcoal.", 38000, False, True, True, "tandoori-chicken.jpg"),
                ("Paneer Tikka", "Charred cottage cheese skewers with capsicum.", 29000, True, True, True, "paneer-tikka.jpg"),
                ("Chicken Seekh Kebab", "Minced chicken skewers with mint and coriander.", 34000, False, False, True, "chicken-seekh-kebab.jpg"),
                ("Chicken Tikka", "Boneless coal-smoked thigh cuts with chaat masala.", 33000, False, False, True, "chicken-tikka.jpg"),
            ]),
            ("Curries & Breads", [
                ("Butter Chicken", "Smoked chicken in plum tomato and cultured butter.", 39000, False, True, True, "butter-chicken.jpg"),
                ("Dal Makhani", "Slow-simmered black urad lentils with cream.", 28000, True, True, True, "dal-makhani.jpg"),
                ("Palak Paneer", "Blanched spinach tempered with garlic and cumin.", 30000, True, False, True, "palak-paneer.jpg"),
                ("Rogan Josh", "Lamb shoulder braised in Kashmiri chilli gravy.", 46000, False, False, True, "rogan-josh.jpg"),
                ("Garlic Naan", "Hand-stretched tandoor bread with garlic butter.", 7500, True, False, True, "garlic-naan.jpg"),
                ("Butter Naan", "Blistered leavened naan brushed with salted butter.", 6500, True, False, True, "butter-naan.jpg"),
                ("Tandoori Roti", "Whole-wheat clay-oven flatbread.", 4500, True, False, True, "tandoori-roti.jpg"),
                ("Jeera Rice", "Basmati tossed with toasted cumin seeds.", 18000, True, False, True, "jeera-rice.jpg"),
            ]),
        ],
    },
    {
        "name": "Nizam Dum House",
        "cuisine": "Biryani, Mughlai",
        "area": "Koramangala",
        "description": "Dough-sealed handi biryanis layered with saffron milk, mint, and crisp birista.",
        "cover_image": IMG + "hyderabadi-chicken-biryani.jpg",
        "delivery_time_mins": 32,
        "delivery_fee_paise": 2500,
        "min_order_paise": 19900,
        "avg_for_two_paise": 60000,
        "is_pure_veg": False,
        "is_featured": True,
        "categories": [
            ("Dum Biryanis", [
                ("Hyderabadi Chicken Biryani", "Aged basmati with saffron, mint, and spiced chicken.", 37000, False, True, True, "hyderabadi-chicken-biryani.jpg"),
                ("Mutton Dum Biryani", "Bone-in goat steamed with kewra and whole spices.", 45000, False, True, True, "mutton-biryani.jpg"),
                ("Subz Dum Biryani", "Seasonal vegetables and paneer in aromatic rice.", 29000, True, False, True, "vegetable-biryani.jpg"),
                ("Boneless Chicken Biryani", "Charred tikka pieces folded into dum rice.", 39000, False, False, True, "hyderabadi-chicken-biryani.jpg"),
                ("Egg Masala Biryani", "Spiced boiled eggs layered in saffron basmati.", 27000, False, False, True, "vegetable-biryani.jpg"),
                ("Jeera Pulao", "Mild cumin-tempered long grain rice.", 19000, True, False, True, "jeera-rice.jpg"),
            ]),
            ("Kebabs & Desserts", [
                ("Nizami Chicken Tikka", "Smoked morsels served with mint chutney.", 34000, False, False, True, "chicken-tikka.jpg"),
                ("Mutton Seekh Platter", "Peppery minced skewers from the coal grill.", 42000, False, False, False, "chicken-seekh-kebab.jpg"),
                ("Paneer Malai Tikka", "Creamy grilled cottage cheese cubes.", 29500, True, False, True, "paneer-tikka.jpg"),
                ("Tandoori Chicken Quarter", "Charred leg quarter with pickled onions.", 23000, False, False, True, "tandoori-chicken.jpg"),
                ("Double Gulab Jamun", "Warm cardamom syrup milk dumplings.", 15000, True, True, True, "gulab-jamun.jpg"),
                ("Saffron Rasmalai", "Soft chenna soaked in pistachio reduced milk.", 18000, True, False, True, "rasmalai.jpg"),
                ("Mango Lassi", "Chilled Alphonso mango yogurt churn.", 14000, True, False, True, "mango-lassi.jpg"),
            ]),
        ],
    },
    {
        "name": "Dakshin Tiffin Co.",
        "cuisine": "South Indian",
        "area": "Jayanagar",
        "description": "Crisp ghee roast dosas, pillowy steamed idlis, and brass-tumbler filter coffee.",
        "cover_image": IMG + "masala-dosa.jpg",
        "delivery_time_mins": 22,
        "delivery_fee_paise": 2000,
        "min_order_paise": 9900,
        "avg_for_two_paise": 30000,
        "is_pure_veg": True,
        "is_featured": True,
        "categories": [
            ("Dosas & Uttapam", [
                ("Masala Dosa", "Crisp fermented crepe with spiced potato palya.", 12000, True, True, True, "masala-dosa.jpg"),
                ("Mysore Ghee Roast", "Red-garlic chutney dosa roasted in pure ghee.", 14500, True, True, True, "masala-dosa.jpg"),
                ("Rava Onion Dosa", "Lacy semolina dosa speckled with green chillies.", 13500, True, False, True, "masala-dosa.jpg"),
                ("Podi Masala Dosa", "Dusted with roasted lentil gunpowder and ghee.", 14000, True, False, True, "masala-dosa.jpg"),
                ("Onion Tomato Uttapam", "Thick savoury pancake topped with fresh veggies.", 13000, True, False, True, "uttapam.jpg"),
                ("Mixed Veg Uttapam", "Carrot, onion, coriander, and green chilli base.", 14000, True, False, True, "uttapam.jpg"),
            ]),
            ("Idli, Vada & Coffee", [
                ("Steamed Idli (3 pcs)", "Soft rice cakes with drumstick sambar.", 8500, True, True, True, "idli-sambar.jpg"),
                ("Medu Vada (2 pcs)", "Crisp lentil doughnuts served hot with chutney.", 9500, True, False, True, "vada-sambar.jpg"),
                ("Idli Vada Combo", "Two idlis and one medu vada in warm sambar.", 11000, True, True, True, "idli-sambar.jpg"),
                ("Ghee Podi Idli", "Tossed in house spice powder and clarified butter.", 12500, True, False, True, "idli-sambar.jpg"),
                ("Filter Coffee", "Chicory-blended decoction frothed with hot milk.", 6500, True, True, True, "filter-coffee.jpg"),
                ("Masala Chai", "Ginger-cardamom brewed Assam milk tea.", 6000, True, False, True, "masala-chai.jpg"),
                ("Mini Rasmalai Cup", "Chilled saffron sweet to finish breakfast.", 14000, True, False, False, "rasmalai.jpg"),
            ]),
        ],
    },
    {
        "name": "Wok & Steam",
        "cuisine": "Chinese, Asian",
        "area": "HSR Layout",
        "description": "High-flame tossed fried rice, handmade steamed momos, and glossy Manchurian bowls.",
        "cover_image": IMG + "manchurian.jpg",
        "delivery_time_mins": 26,
        "delivery_fee_paise": 2500,
        "min_order_paise": 14900,
        "avg_for_two_paise": 48000,
        "is_pure_veg": False,
        "is_featured": True,
        "categories": [
            ("Dim Sum & Starters", [
                ("Steamed Veg Momos", "Thin-wrapped dumplings with spicy red chutney.", 16000, True, True, True, "veg-momos.jpg"),
                ("Chicken Steamed Momos", "Juicy ginger-scallion minced chicken dumplings.", 19500, False, True, True, "veg-momos.jpg"),
                ("Pan-Tossed Chilli Momos", "Crisp momos glazed in garlic chilli sauce.", 22000, True, False, True, "veg-momos.jpg"),
                ("Veg Manchurian Dry", "Crisp vegetable balls in soy-ginger glaze.", 21000, True, True, True, "manchurian.jpg"),
                ("Gobi Manchurian", "Batter-fried cauliflower tossed with spring onions.", 19500, True, False, True, "manchurian.jpg"),
                ("Chilli Chicken Dry", "Wok-seared chicken with bell peppers and green chilli.", 26000, False, False, True, "chicken-tikka.jpg"),
            ]),
            ("Rice & Bowls", [
                ("Veg Fried Rice", "Smoky jasmine rice with wok-tossed vegetables.", 21000, True, True, True, "fried-rice.jpg"),
                ("Schezwan Fried Rice", "Fiery house chilli-garlic fried rice.", 23000, True, False, True, "fried-rice.jpg"),
                ("Chicken Fried Rice", "Classic soy-tossed rice with shredded chicken.", 25500, False, False, True, "fried-rice.jpg"),
                ("Egg Fried Rice", "Fluffy rice scrambled with farm egg and scallions.", 22000, False, False, True, "fried-rice.jpg"),
                ("Manchurian Gravy Bowl", "Vegetable Manchurian served over garlic rice.", 27500, True, False, True, "manchurian.jpg"),
                ("Crispy Lotus Fries", "Lightly spiced shoestring fries with chilli mayo.", 15000, True, False, True, "french-fries.jpg"),
                ("Iced Coffee Brew", "Chilled strong coffee lightly sweetened.", 13500, True, False, True, "cold-coffee.jpg"),
            ]),
        ],
    },
    {
        "name": "Forno Crust",
        "cuisine": "Italian, Pizza",
        "area": "Whitefield",
        "description": "Long-fermented sourdough pizzas, slow-simmered sauces, and al-dente penne.",
        "cover_image": IMG + "margherita-pizza.jpg",
        "delivery_time_mins": 34,
        "delivery_fee_paise": 3000,
        "min_order_paise": 24900,
        "avg_for_two_paise": 75000,
        "is_pure_veg": False,
        "is_featured": True,
        "categories": [
            ("Pizzas", [
                ("Classic Margherita", "Crushed tomato, fresh mozzarella, and sweet basil.", 32000, True, True, True, "margherita-pizza.jpg"),
                ("Pepperoni Sourdough", "Crisp pepperoni curls with bubbling provolone.", 46000, False, True, True, "pepperoni-pizza.jpg"),
                ("Roasted Garlic & Basil", "Blistered cherry tomatoes and confit garlic oil.", 35000, True, False, True, "margherita-pizza.jpg"),
                ("Smoked Paneer Pizza", "Tandoor-charred paneer, red onion, and oregano.", 39000, True, False, True, "margherita-pizza.jpg"),
                ("Spicy Chicken Feast", "Roast chicken tikka, jalapeños, and mozzarella.", 44000, False, False, True, "pepperoni-pizza.jpg"),
                ("Farmhouse Veg Pizza", "Bell peppers, mushrooms, olives, and sweet corn.", 37000, True, False, True, "margherita-pizza.jpg"),
            ]),
            ("Pasta & Sides", [
                ("Penne Arrabbiata", "Spicy crushed tomato sauce with fresh basil.", 29000, True, True, True, "penne-pasta.jpg"),
                ("Creamy Alfredo Penne", "Parmesan cream sauce with roasted garlic.", 31000, True, False, True, "penne-pasta.jpg"),
                ("Chicken Pesto Penne", "Basil pesto tossed with grilled chicken strips.", 36000, False, False, True, "penne-pasta.jpg"),
                ("Garlic Herb Bread", "Oven-baked flatbread with parsley garlic butter.", 14000, True, False, True, "garlic-naan.jpg"),
                ("Salted Herb Fries", "Crisp potato fries with rosemary salt.", 15000, True, False, True, "french-fries.jpg"),
                ("Walnut Brownie", "Rich dark cocoa square served warm.", 19000, True, False, True, "chocolate-brownie.jpg"),
                ("Cold Coffee Shake", "Blended espresso milk over ice.", 15000, True, False, True, "cold-coffee.jpg"),
            ]),
        ],
    },
    {
        "name": "Grill & Bun",
        "cuisine": "Burgers, Fast Food",
        "area": "Church Street",
        "description": "Flat-top smashed patties in toasted brioche buns with crisp seasoned fries.",
        "cover_image": IMG + "smash-burger.jpg",
        "delivery_time_mins": 24,
        "delivery_fee_paise": 2000,
        "min_order_paise": 14900,
        "avg_for_two_paise": 52000,
        "is_pure_veg": False,
        "is_featured": True,
        "categories": [
            ("Smash Burgers", [
                ("Double Cheese Smash", "Twin seared patties, cheddar melt, house sauce.", 29000, False, True, True, "smash-burger.jpg"),
                ("Classic Chicken Burger", "Crispy spiced chicken fillet with slaw.", 24000, False, True, True, "smash-burger.jpg"),
                ("Crispy Aloo Crunch Burger", "Herbed potato patty with lettuce and mustard.", 17000, True, False, True, "smash-burger.jpg"),
                ("Charred Paneer Burger", "Grilled tikka paneer with mint mayo.", 23000, True, False, True, "smash-burger.jpg"),
                ("BBQ Melt Burger", "Smoky glaze, caramelised onions, double cheese.", 31000, False, False, True, "smash-burger.jpg"),
                ("Spicy Fiery Burger", "Green chilli slaw, jalapeños, pepper jack.", 26000, False, False, False, "smash-burger.jpg"),
            ]),
            ("Fries, Rolls & Shakes", [
                ("Classic Salted Fries", "Golden crisp double-fried potato strips.", 12000, True, True, True, "french-fries.jpg"),
                ("Peri Peri Fries", "Tossed hot with tangy chilli-garlic seasoning.", 14500, True, True, True, "french-fries.jpg"),
                ("Cheesy Loaded Fries", "Topped with warm cheddar sauce and scallions.", 19000, True, False, True, "french-fries.jpg"),
                ("Chicken Kathi Wrap", "Flaky wrap stuffed with smoked chicken and onions.", 21000, False, False, True, "kathi-roll.jpg"),
                ("Cold Coffee", "Thick chilled espresso cream blend.", 14000, True, False, True, "cold-coffee.jpg"),
                ("Mango Thick Shake", "Alphonso mango churned with chilled milk.", 16000, True, False, True, "mango-lassi.jpg"),
                ("Fudge Brownie", "Dense dark chocolate brownie.", 17000, True, False, True, "chocolate-brownie.jpg"),
            ]),
        ],
    },
    {
        "name": "Chaat Gali",
        "cuisine": "Street Food, North Indian",
        "area": "Malleshwaram",
        "description": "Old-market pani puri, sizzling pav bhaji, chole bhature, and crisp samosa chaat.",
        "cover_image": IMG + "pani-puri.jpg",
        "delivery_time_mins": 20,
        "delivery_fee_paise": 1500,
        "min_order_paise": 9900,
        "avg_for_two_paise": 28000,
        "is_pure_veg": True,
        "is_featured": False,
        "categories": [
            ("Street Classics", [
                ("Pani Puri (8 pcs)", "Semolina shells with mint and tamarind water.", 11000, True, True, True, "pani-puri.jpg"),
                ("Samosa Chaat", "Crushed samosa under chickpeas and whipped curd.", 14000, True, True, True, "samosa-chaat.jpg"),
                ("Aloo Tikki Chaat", "Crisp pea-stuffed potato patties with chutneys.", 15000, True, False, True, "aloo-tikki.jpg"),
                ("Chole Bhature", "Two fluffy puffed breads with spiced chickpea curry.", 19000, True, True, True, "chole-bhature.jpg"),
                ("Butter Pav Bhaji", "Slow-mashed vegetable curry with toasted pav.", 17000, True, True, True, "pav-bhaji.jpg"),
                ("Mumbai Vada Pav", "Spiced potato fritter in garlic-chutney bun.", 8500, True, False, True, "vada-pav.jpg"),
                ("Cheese Pav Bhaji", "Loaded pav bhaji finished with grated cheddar.", 20000, True, False, True, "pav-bhaji.jpg"),
            ]),
            ("Parathas & Drinks", [
                ("Aloo Paratha", "Stuffed whole-wheat paratha with pickle and curd.", 12000, True, False, True, "aloo-paratha.jpg"),
                ("Hara Bhara Bites", "Spinach-pea medallions with mint dip.", 16500, True, False, True, "hara-bhara-kebab.jpg"),
                ("Cutting Masala Chai", "Strong ginger-clove milk tea.", 6000, True, False, True, "masala-chai.jpg"),
                ("Kesar Mango Lassi", "Saffron mango churned thick yogurt drink.", 12500, True, False, True, "mango-lassi.jpg"),
                ("Warm Gulab Jamun", "Two syrupy milk-solid dumplings.", 12000, True, False, True, "gulab-jamun.jpg"),
                ("Chilled Rasmalai", "Saffron milk chenna discs.", 15000, True, False, True, "rasmalai.jpg"),
            ]),
        ],
    },
    {
        "name": "Malabar Coast Kitchen",
        "cuisine": "Coastal, South Indian",
        "area": "Lavelle Road",
        "description": "Tangy kokum fish curries, roasted Malabar spices, and aromatic ghee rice.",
        "cover_image": IMG + "fish-curry.jpg",
        "delivery_time_mins": 36,
        "delivery_fee_paise": 3500,
        "min_order_paise": 24900,
        "avg_for_two_paise": 82000,
        "is_pure_veg": False,
        "is_featured": False,
        "categories": [
            ("Coastal Curries", [
                ("Malabar Fish Curry", "Tangy tamarind-coconut kingfish curry.", 42000, False, True, True, "fish-curry.jpg"),
                ("Allepey Fish Masala", "Raw mango and coconut milk simmered curry.", 44000, False, False, True, "fish-curry.jpg"),
                ("Coastal Chicken Roast", "Slow-roasted shallots, curry leaf, black pepper.", 35000, False, True, True, "rogan-josh.jpg"),
                ("Pepper Mutton Curry", "Cracked Tellicherry pepper lamb gravy.", 47000, False, False, True, "rogan-josh.jpg"),
                ("Coconut Veg Stew", "Mild ginger-coconut seasonal vegetable curry.", 28000, True, False, True, "palak-paneer.jpg"),
                ("Dal Tadka Coastal", "Tempered lentils with garlic and curry leaf.", 23000, True, False, True, "dal-makhani.jpg"),
            ]),
            ("Rice & Tiffin", [
                ("Ghee Jeera Rice", "Fragrant basmati with clarified butter and cumin.", 19000, True, False, True, "jeera-rice.jpg"),
                ("Malabar Chicken Biryani", "Short-grain aromatic rice with spiced chicken.", 38000, False, True, True, "hyderabadi-chicken-biryani.jpg"),
                ("Malabar Veg Biryani", "Herb-steamed vegetable rice with raita.", 29000, True, False, True, "vegetable-biryani.jpg"),
                ("Crispy Masala Dosa", "Golden roasted dosa with potato filling.", 14000, True, False, True, "masala-dosa.jpg"),
                ("Steamed Idli Plate", "Soft idlis ideal for mopping fish curry.", 10000, True, False, True, "idli-sambar.jpg"),
                ("South Filter Coffee", "Brass-brewed dark roast milk coffee.", 7500, True, False, True, "filter-coffee.jpg"),
                ("Mango Lassi", "Sweet Alphonso mango yogurt drink.", 14000, True, False, True, "mango-lassi.jpg"),
            ]),
        ],
    },
    {
        "name": "Kathi Express",
        "cuisine": "Rolls, North Indian",
        "area": "BTM Layout",
        "description": "Kolkata-style flaky egg-layered parathas wrapped tight around smoky fillings.",
        "cover_image": IMG + "kathi-roll.jpg",
        "delivery_time_mins": 21,
        "delivery_fee_paise": 1500,
        "min_order_paise": 9900,
        "avg_for_two_paise": 35000,
        "is_pure_veg": False,
        "is_featured": False,
        "categories": [
            ("Signature Rolls", [
                ("Double Chicken Tikka Roll", "Charred chicken tikka with lime onion salad.", 22000, False, True, True, "kathi-roll.jpg"),
                ("Egg Chicken Kathi Roll", "Egg-coated flaky paratha with spiced chicken.", 24000, False, True, True, "kathi-roll.jpg"),
                ("Paneer Tikka Roll", "Smoky cottage cheese cubes with mint chutney.", 19500, True, True, True, "kathi-roll.jpg"),
                ("Seekh Kebab Roll", "Juicy minced skewer rolled with green chutney.", 25000, False, False, True, "kathi-roll.jpg"),
                ("Aloo Masala Roll", "Spiced potato filling in crisp lachha wrap.", 13500, True, False, True, "kathi-roll.jpg"),
                ("Hara Bhara Wrap", "Crispy spinach-pea patties wrapped with curd dip.", 17000, True, False, True, "hara-bhara-kebab.jpg"),
            ]),
            ("Combos & Sides", [
                ("Tandoori Chicken Plate", "Half smoky chicken with pickled onion.", 36000, False, False, True, "tandoori-chicken.jpg"),
                ("Peri Peri Fries", "Spiced crisp fries ideal alongside rolls.", 13000, True, False, True, "french-fries.jpg"),
                ("Aloo Paratha Combo", "Stuffed paratha served with pickle.", 13000, True, False, True, "aloo-paratha.jpg"),
                ("Samosa Chaat Cup", "Tangy chickpea chaat snack.", 13500, True, False, True, "samosa-chaat.jpg"),
                ("Masala Chai", "Warm ginger-cardamom chai.", 7000, True, False, True, "masala-chai.jpg"),
                ("Cold Coffee", "Chilled sweet coffee bottle.", 12000, True, False, True, "cold-coffee.jpg"),
                ("Gulab Jamun Box", "Two warm cardamom dumplings.", 12000, True, False, True, "gulab-jamun.jpg"),
            ]),
        ],
    },
    {
        "name": "Punjabi Rasoi",
        "cuisine": "North Indian, Punjabi",
        "area": "Marathahalli",
        "description": "Hearty Amritsari-style chole, slow-cooked black dal, and butter-glazed parathas.",
        "cover_image": IMG + "dal-makhani.jpg",
        "delivery_time_mins": 30,
        "delivery_fee_paise": 2500,
        "min_order_paise": 17900,
        "avg_for_two_paise": 54000,
        "is_pure_veg": True,
        "is_featured": False,
        "categories": [
            ("Punjabi Mains", [
                ("Amritsari Chole Bhature", "Rich spiced chickpeas with two puffy bhature.", 21000, True, True, True, "chole-bhature.jpg"),
                ("Pindi Dal Makhani", "Overnight slow-simmered black lentils.", 26500, True, True, True, "dal-makhani.jpg"),
                ("Sarson Palak Paneer", "Fresh greens puree with house-made paneer.", 28500, True, False, True, "palak-paneer.jpg"),
                ("Paneer Tikka Masala", "Tandoori paneer simmered in spiced tomato gravy.", 31000, True, False, True, "paneer-tikka.jpg"),
                ("Aloo Tikki Platter", "Griddle-seared potato patties with tamarind dip.", 16500, True, False, True, "aloo-tikki.jpg"),
                ("Hara Bhara Kebab", "Green pea and spinach tandoor medallions.", 21000, True, False, True, "hara-bhara-kebab.jpg"),
            ]),
            ("Breads & Lassi", [
                ("Stuffed Aloo Paratha", "Whole-wheat paratha packed with spiced potato.", 12500, True, True, True, "aloo-paratha.jpg"),
                ("Garlic Butter Naan", "Clay-oven naan brushed with garlic butter.", 7500, True, False, True, "garlic-naan.jpg"),
                ("Plain Butter Naan", "Soft blistered naan.", 6000, True, False, True, "butter-naan.jpg"),
                ("Tandoori Roti", "Whole-wheat flatbread.", 4500, True, False, True, "tandoori-roti.jpg"),
                ("Jeera Basmati Rice", "Steamed cumin rice.", 17500, True, False, True, "jeera-rice.jpg"),
                ("Patiala Mango Lassi", "Rich churned Alphonso mango curd drink.", 14000, True, True, True, "mango-lassi.jpg"),
                ("Rasmalai Pair", "Two chilled pistachio-saffron discs.", 17500, True, False, True, "rasmalai.jpg"),
            ]),
        ],
    },
    {
        "name": "Oven & Cocoa",
        "cuisine": "Desserts, Bakery",
        "area": "Indiranagar",
        "description": "Rich dark cocoa brownies, layered chocolate cakes, and Indian milk sweets.",
        "cover_image": IMG + "chocolate-cake.jpg",
        "delivery_time_mins": 25,
        "delivery_fee_paise": 2000,
        "min_order_paise": 12900,
        "avg_for_two_paise": 40000,
        "is_pure_veg": True,
        "is_featured": True,
        "categories": [
            ("Cakes & Brownies", [
                ("Belgian Chocolate Cake Slice", "Moist cocoa sponge with dark ganache.", 21000, True, True, True, "chocolate-cake.jpg"),
                ("Warm Walnut Brownie", "Fudgy dark chocolate square baked fresh.", 16500, True, True, True, "chocolate-brownie.jpg"),
                ("Salted Caramel Brownie", "Gooey brownie swirled with sea-salt caramel.", 18500, True, False, True, "chocolate-brownie.jpg"),
                ("Double Truffle Pastry", "Rich layered chocolate mousse slice.", 23000, True, False, True, "chocolate-cake.jpg"),
                ("Brownie Box of 4", "Four classic dark fudge squares for sharing.", 58000, True, False, True, "chocolate-brownie.jpg"),
                ("Celebration Mini Cake", "Half-pound chocolate truffle cake.", 49000, True, False, True, "chocolate-cake.jpg"),
            ]),
            ("Indian Sweets & Brews", [
                ("Saffron Rasmalai (3 pcs)", "Chilled reduced milk chenna discs.", 19500, True, True, True, "rasmalai.jpg"),
                ("Rose Gulab Jamun (4 pcs)", "Soft milk dumplings in cardamom syrup.", 18000, True, True, True, "gulab-jamun.jpg"),
                ("Iced Mocha Coffee", "Espresso shaken over milk and cocoa.", 15500, True, False, True, "cold-coffee.jpg"),
                ("Classic Cold Coffee", "Smooth chilled espresso cream drink.", 14000, True, False, True, "cold-coffee.jpg"),
                ("Alphonso Mango Lassi", "Sweet mango yogurt blend.", 15000, True, False, True, "mango-lassi.jpg"),
                ("Spiced Masala Chai", "Aromatic ginger-cardamom tea.", 9000, True, False, True, "masala-chai.jpg"),
                ("Warm Filter Coffee", "Classic South Indian brew.", 8500, True, False, False, "filter-coffee.jpg"),
            ]),
        ],
    },
    {
        "name": "Green Bowl Kitchen",
        "cuisine": "Healthy, North Indian",
        "area": "Ulsoor",
        "description": "Balanced everyday vegetarian plates, grilled skewers, spinach curries, and light breads.",
        "cover_image": IMG + "palak-paneer.jpg",
        "delivery_time_mins": 27,
        "delivery_fee_paise": 0,
        "min_order_paise": 14900,
        "avg_for_two_paise": 46000,
        "is_pure_veg": True,
        "is_featured": False,
        "categories": [
            ("Wholesome Bowls", [
                ("Palak Paneer Rice Bowl", "Iron-rich spinach paneer over jeera basmati.", 27000, True, True, True, "palak-paneer.jpg"),
                ("Dal Makhani Meal Box", "Black lentils paired with two tandoori rotis.", 26000, True, True, True, "dal-makhani.jpg"),
                ("Herb Veg Biryani Bowl", "Light vegetable dum rice with raita.", 25500, True, False, True, "vegetable-biryani.jpg"),
                ("Chole Protein Bowl", "Spiced chickpeas with cumin basmati.", 22000, True, False, True, "chole-bhature.jpg"),
                ("Steamed Idli Light Box", "Four soft idlis with fresh drumstick sambar.", 11500, True, False, True, "idli-sambar.jpg"),
                ("Grilled Paneer Tikka Box", "Smoked cottage cheese with salad and chutney.", 28500, True, True, True, "paneer-tikka.jpg"),
            ]),
            ("Light Plates & Drinks", [
                ("Hara Bhara Kebab (6 pcs)", "Pan-seared spinach and green pea patties.", 20500, True, False, True, "hara-bhara-kebab.jpg"),
                ("Veg Uttapam", "Fermented lentil-rice savoury pancake.", 13500, True, False, True, "uttapam.jpg"),
                ("Steamed Veg Momos", "Oil-free steamed dumplings.", 15500, True, False, True, "veg-momos.jpg"),
                ("Whole Wheat Roti (2 pcs)", "Light clay-oven flatbreads.", 7000, True, False, True, "tandoori-roti.jpg"),
                ("Jeera Rice Portion", "Fluffy cumin basmati.", 16500, True, False, True, "jeera-rice.jpg"),
                ("Mango Yogurt Lassi", "Fresh fruit curd drink.", 13500, True, False, True, "mango-lassi.jpg"),
                ("Ginger Masala Chai", "Freshly crushed spice tea.", 7500, True, False, True, "masala-chai.jpg"),
            ]),
        ],
    },
]


def _seed_addons_for_dish(dish: Dish) -> None:
    if dish.addon_groups:
        return
    if not dish.is_veg or any(k in dish.name.lower() for k in ("biryani", "curry", "dal", "paneer", "chicken", "josh", "chole", "bhaji")):
        spice = DishAddonGroup(dish_id=dish.id, name="Spice level", is_required=True, min_select=1, max_select=1, sort_order=1)
        db.session.add(spice)
        db.session.flush()
        for idx, label in enumerate(("Mild", "Medium", "Spicy"), start=1):
            db.session.add(DishAddon(group_id=spice.id, name=label, price_paise=0, is_veg=True, sort_order=idx))

    extras = DishAddonGroup(dish_id=dish.id, name="Add extras", is_required=False, min_select=0, max_select=3, sort_order=2)
    db.session.add(extras)
    db.session.flush()
    lower_name = dish.name.lower()
    if any(k in lower_name for k in ("pizza", "pasta", "burger")):
        opts = [("Extra cheese", 4500), ("Jalapeños", 3000), ("Garlic dip", 2500)]
    elif any(k in lower_name for k in ("dosa", "idli", "vada", "uttapam")):
        opts = [("Extra ghee", 2500), ("Extra sambar", 2000), ("Coconut chutney", 2000)]
    elif any(k in lower_name for k in ("momo", "fried rice", "manchurian")):
        opts = [("Extra chilli oil", 2000), ("Schezwan dip", 2500), ("Spring onions", 1500)]
    else:
        opts = [("Mint chutney", 2000), ("Raita cup", 3500), ("Extra butter", 2500)]
    for idx, (label, price) in enumerate(opts, start=1):
        db.session.add(DishAddon(group_id=extras.id, name=label, price_paise=price, is_veg=True, sort_order=idx))


def _ensure_user(name: str, email: str, password: str, role: str, phone: str) -> User:
    user = User.query.filter_by(email=email).first()
    if user is None:
        user = User(
            name=name,
            email=email,
            phone=phone,
            password_hash=generate_password_hash(password),
            role=role,
        )
        if role == "customer":
            user.profile = CustomerProfile(diet_preference="all")
        db.session.add(user)
        db.session.flush()
    return user


def seed_all():
    app = create_app()
    with app.app_context():
        db.create_all()

        customer = _ensure_user("Ananya Rao", "customer@zafra.demo", "Customer@2026", "customer", "9876543210")
        customer2 = _ensure_user("Rohan Kulkarni", "rohan@zafra.demo", "Customer@2026", "customer", "9876500112")
        owner_bhatti = _ensure_user("Vikram Mehta", "owner@zafra.demo", "Owner@2026", "owner", "9845012345")
        owner_nizam = _ensure_user("Farhan Siddiqui", "nizam.owner@zafra.demo", "Owner@2026", "owner", "9845098765")

        if Address.query.filter_by(user_id=customer.id).count() == 0:
            db.session.add_all([
                Address(
                    user_id=customer.id,
                    label="Home",
                    recipient_name="Ananya Rao",
                    phone="9876543210",
                    line1="18, 100 Feet Road",
                    line2="HAL 2nd Stage, Indiranagar",
                    landmark="Near Metro Station",
                    city="Bengaluru",
                    pincode="560038",
                    is_default=True,
                ),
                Address(
                    user_id=customer.id,
                    label="Work",
                    recipient_name="Ananya Rao",
                    phone="9876543210",
                    line1="Floor 4, Embassy GolfLinks",
                    line2="Domlur",
                    landmark="Intermediate Ring Road",
                    city="Bengaluru",
                    pincode="560071",
                    is_default=False,
                ),
            ])
            db.session.flush()

        restaurants_by_slug = {}
        dish_count = 0

        for idx, spec in enumerate(RESTAURANT_SPECS):
            slug = slugify(spec["name"])
            rest = Restaurant.query.filter_by(slug=slug).first()
            if rest is None:
                rest = Restaurant(
                    name=spec["name"],
                    slug=slug,
                    description=spec["description"],
                    cuisine=spec["cuisine"],
                    area=spec["area"],
                    city="Bengaluru",
                    cover_image=spec["cover_image"],
                    logo_image=spec["cover_image"],
                    delivery_time_mins=spec["delivery_time_mins"],
                    delivery_fee_paise=spec["delivery_fee_paise"],
                    min_order_paise=spec["min_order_paise"],
                    avg_for_two_paise=spec["avg_for_two_paise"],
                    opening_time="11:00",
                    closing_time="23:00",
                    is_open=True,
                    is_pure_veg=spec["is_pure_veg"],
                    is_featured=spec["is_featured"],
                    is_active=True,
                )
                db.session.add(rest)
                db.session.flush()
            restaurants_by_slug[slug] = rest

            for c_idx, (cat_name, dishes_list) in enumerate(spec["categories"], start=1):
                cat_slug = slugify(cat_name)
                cat = Category.query.filter_by(restaurant_id=rest.id, slug=cat_slug).first()
                if cat is None:
                    cat = Category(restaurant_id=rest.id, name=cat_name, slug=cat_slug, sort_order=c_idx)
                    db.session.add(cat)
                    db.session.flush()

                for d_idx, (d_name, d_desc, d_price, is_veg, is_best, is_avail, img_file) in enumerate(dishes_list, start=1):
                    d_slug = slugify(d_name)
                    dish = Dish.query.filter_by(restaurant_id=rest.id, slug=d_slug).first()
                    if dish is None:
                        dish = Dish(
                            restaurant_id=rest.id,
                            category_id=cat.id,
                            name=d_name,
                            slug=d_slug,
                            description=d_desc,
                            price_paise=d_price,
                            image_url=IMG + img_file,
                            is_veg=is_veg,
                            is_bestseller=is_best,
                            is_available=is_avail,
                            prep_time_mins=15 + (d_idx % 4) * 5,
                            sort_order=d_idx,
                        )
                        db.session.add(dish)
                        db.session.flush()
                        _seed_addons_for_dish(dish)
                    dish_count += 1

        # Link demo owners
        bhatti = restaurants_by_slug["bhatti-14"]
        nizam = restaurants_by_slug["nizam-dum-house"]
        for u, r in ((owner_bhatti, bhatti), (owner_nizam, nizam)):
            if not RestaurantOwner.query.filter_by(user_id=u.id, restaurant_id=r.id).first():
                db.session.add(RestaurantOwner(user_id=u.id, restaurant_id=r.id, is_primary=True))

        # Seed coupons
        now = utcnow()
        coupons_data = [
            ("WELCOME100", "Flat ₹100 off your first order", "Valid across all Zafra kitchens on orders of ₹299 or more.", "flat", 10000, None, 29900, None),
            ("ZAFRA20", "20% off up to ₹150", "Save on meals above ₹349 from any kitchen.", "percent", 20, 15000, 34900, None),
            ("BHATTI50", "₹50 off at Bhatti 14", "Valid exclusively on Bhatti 14 orders above ₹249.", "flat", 5000, None, 24900, bhatti.id),
            ("FEAST15", "15% off up to ₹200", "Great for family orders above ₹599.", "percent", 15, 20000, 59900, None),
        ]
        for code, title, desc, dtype, dval, max_d, min_o, rest_id in coupons_data:
            if not Coupon.query.filter_by(code=code).first():
                db.session.add(
                    Coupon(
                        code=code,
                        title=title,
                        description=desc,
                        discount_type=dtype,
                        discount_value=dval,
                        max_discount_paise=max_d,
                        min_order_paise=min_o,
                        restaurant_id=rest_id,
                        usage_limit=500,
                        valid_from=now - timedelta(days=1),
                        valid_until=now + timedelta(days=365),
                        is_active=True,
                    )
                )

        # Seed favourites
        for slug in ("bhatti-14", "dakshin-tiffin-co"):
            rest = restaurants_by_slug[slug]
            if not Favourite.query.filter_by(user_id=customer.id, restaurant_id=rest.id).first():
                db.session.add(Favourite(user_id=customer.id, restaurant_id=rest.id))

        db.session.flush()

        # Seed realistic sample orders + genuine Rating records
        sample_orders = [
            ("ZF-SEED-0001", customer, "bhatti-14", "butter-chicken", "garlic-naan", "delivered", "paid", "cod", 5, "Smoky gravy and soft naan, arrived piping hot."),
            ("ZF-SEED-0002", customer2, "bhatti-14", "paneer-tikka", "dal-makhani", "delivered", "paid", "mock_online", 4, "Dal makhani was rich and creamy."),
            ("ZF-SEED-0003", customer, "bhatti-14", "tandoori-chicken-half", "butter-naan", "preparing", "paid", "mock_online", None, ""),
            ("ZF-SEED-0004", customer, "nizam-dum-house", "hyderabadi-chicken-biryani", "double-gulab-jamun", "delivered", "paid", "cod", 5, "Fragrant saffron rice and generous portions."),
            ("ZF-SEED-0005", customer2, "dakshin-tiffin-co", "masala-dosa", "filter-coffee", "delivered", "paid", "cod", 5, "Crisp dosa with fresh coconut chutney."),
            ("ZF-SEED-0006", customer, "forno-crust", "classic-margherita", "penne-arrabbiata", "delivered", "paid", "mock_online", 4, "Good sourdough crust."),
            ("ZF-SEED-0007", customer2, "wok-steam", "steamed-veg-momos", "veg-fried-rice", "delivered", "paid", "cod", 4, "Spicy momo chutney hit the spot."),
            ("ZF-SEED-0008", customer, "grill-bun", "double-cheese-smash", "peri-peri-fries", "delivered", "paid", "mock_online", 5, "Juicy burger and crisp fries."),
        ]
        default_addr = Address.query.filter_by(user_id=customer.id).first()

        for order_no, user, r_slug, d1_slug, d2_slug, st, pay_st, pay_m, score, comment in sample_orders:
            if Order.query.filter_by(order_number=order_no).first():
                continue
            rest = restaurants_by_slug[r_slug]
            d1 = Dish.query.filter_by(restaurant_id=rest.id, slug=d1_slug).first()
            d2 = Dish.query.filter_by(restaurant_id=rest.id, slug=d2_slug).first()
            if not d1 or not d2:
                continue
            sub = d1.price_paise + d2.price_paise
            tax = (sub * 500 + 5000) // 10000
            dfee = rest.delivery_fee_paise
            tot = sub + tax + dfee
            order = Order(
                order_number=order_no,
                user_id=user.id,
                restaurant_id=rest.id,
                restaurant_name=rest.name,
                address_id=default_addr.id if user.id == customer.id and default_addr else None,
                recipient_name=user.name,
                phone=user.phone or "9876543210",
                delivery_address=default_addr.formatted() if default_addr else "Indiranagar, Bengaluru - 560038",
                payment_method=pay_m,
                payment_status=pay_st,
                status=st,
                subtotal_paise=sub,
                addons_paise=0,
                discount_paise=0,
                delivery_fee_paise=dfee,
                tax_paise=tax,
                total_paise=tot,
                estimated_minutes=rest.delivery_time_mins,
                created_at=now - timedelta(days=2 if st == "delivered" else 0, hours=1),
            )
            order.items = [
                OrderItem(dish_id=d1.id, dish_name=d1.name, is_veg=d1.is_veg, unit_price_paise=d1.price_paise, addons_unit_paise=0, quantity=1, line_total_paise=d1.price_paise),
                OrderItem(dish_id=d2.id, dish_name=d2.name, is_veg=d2.is_veg, unit_price_paise=d2.price_paise, addons_unit_paise=0, quantity=1, line_total_paise=d2.price_paise),
            ]
            db.session.add(order)
            db.session.flush()
            db.session.add(Payment(order_id=order.id, idempotency_key=f"seed-{order_no}", method=pay_m, amount_paise=tot, status="succeeded" if pay_st == "paid" else "pending", provider_ref=f"SEED-{order_no}", is_simulation=True))
            db.session.add(OrderStatusHistory(order_id=order.id, from_status=None, to_status="placed", changed_by_user_id=user.id, note="Order placed."))
            if st != "placed":
                db.session.add(OrderStatusHistory(order_id=order.id, from_status="placed", to_status=st, changed_by_user_id=owner_bhatti.id, note=f"Updated to {st.replace('_', ' ')}."))
            if score is not None and st == "delivered":
                db.session.add(Rating(user_id=user.id, restaurant_id=rest.id, order_id=order.id, score=score, comment=comment))

        if not SupportTicket.query.filter_by(ticket_number="TK-DEMO01").first():
            db.session.add(
                SupportTicket(
                    ticket_number="TK-DEMO01",
                    user_id=customer.id,
                    subject="Extra cutlery request",
                    category="order",
                    message="Please include extra wooden spoons on future orders from Bhatti 14.",
                    status="resolved",
                )
            )

        db.session.commit()

        # Recompute actual restaurant ratings from genuine Rating rows
        for rest in Restaurant.query.all():
            restaurant_service.recompute_restaurant_rating(rest.id)

        print(
            f"Seed complete: {Restaurant.query.count()} restaurants, "
            f"{Dish.query.count()} dishes, {DishAddon.query.count()} add-ons, "
            f"{Coupon.query.count()} coupons, {Order.query.count()} sample orders, "
            f"{Rating.query.count()} genuine ratings."
        )


if __name__ == "__main__":
    seed_all()
