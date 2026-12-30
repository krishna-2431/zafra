import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app
from app.extensions import db
from app.models import Category, Dish, DishAddon, DishAddonGroup, Restaurant
from app.utils.formatting import slugify

IMG = "/static/images/dishes/"

AREAS = [
    "Indiranagar", "Koramangala", "Jayanagar", "HSR Layout", "Whitefield",
    "Malleshwaram", "Church Street", "MG Road", "Lavelle Road", "BTM Layout",
    "Marathahalli", "Ulsoor", "Hebbal", "Yelahanka", "Bellandur",
    "Sarjapur Road", "Banashankari", "Rajajinagar", "Sadashivanagar",
    "Frazer Town", "Richmond Town", "JP Nagar", "Electronic City", "Kalyan Nagar",
]

# 12 cuisine templates x 8 unique real-sounding names = 96 new kitchens (+ 12 flagship = 108 total)
# Each template defines 2 categories x 6 dishes = 12 dishes (+ 156 flagship = 1,308 dishes total)
CUISINE_TEMPLATES = [
    {
        "cuisine": "North Indian, Tandoor",
        "is_pure_veg": False,
        "cover": "butter-chicken.jpg",
        "desc": "Slow-cooked handi gravies, clay-oven kebabs, and fresh tandoor breads.",
        "avg_for_two": 62000,
        "min_order": 14900,
        "names": [
            "Angaara Kitchen", "Tadka Courtyard", "Koyla Hearth", "Copper Handi House",
            "Ghee & Garlic", "Saffron Bhatti", "Mirchi Tandoor", "Ember & Clove",
        ],
        "categories": [
            ("Tandoor Starters", [
                ("Smoked Chicken Tikka", "Boneless thigh cuts roasted over live embers.", 32000, False, True, "chicken-tikka.jpg"),
                ("Charred Paneer Tikka", "Cottage cheese cubes marinated in hung curd.", 28000, True, True, "paneer-tikka.jpg"),
                ("Seekh Kebab Plate", "Minced spiced skewers brushed with butter.", 34000, False, False, "chicken-seekh-kebab.jpg"),
                ("Hara Bhara Medallions", "Spinach and green pea patties with mint dip.", 21000, True, False, "hara-bhara-kebab.jpg"),
                ("Half Tandoori Chicken", "Overnight Kashmiri chilli marinated chicken.", 37500, False, True, "tandoori-chicken.jpg"),
                ("Aloo Tikki Chaat", "Crisp potato patties topped with chutneys.", 16500, True, False, "aloo-tikki.jpg"),
            ]),
            ("Handi Mains & Breads", [
                ("House Butter Chicken", "Smoked chicken simmered in tomato butter gravy.", 38500, False, True, "butter-chicken.jpg"),
                ("Slow Dal Makhani", "Overnight black urad lentils with cream.", 27000, True, True, "dal-makhani.jpg"),
                ("Garlic Palak Paneer", "Blanched spinach tempered with roasted garlic.", 29500, True, False, "palak-paneer.jpg"),
                ("Kashmiri Rogan Josh", "Slow-braised lamb in aromatic fennel gravy.", 45000, False, False, "rogan-josh.jpg"),
                ("Garlic Butter Naan", "Clay-oven flatbread with garlic and coriander.", 7500, True, False, "garlic-naan.jpg"),
                ("Jeera Basmati Rice", "Fluffy cumin-tempered aged basmati rice.", 17500, True, False, "jeera-rice.jpg"),
            ]),
        ],
    },
    {
        "cuisine": "Biryani, Mughlai",
        "is_pure_veg": False,
        "cover": "hyderabadi-chicken-biryani.jpg",
        "desc": "Dum-sealed saffron biryanis, fragrant pulaos, and royal Mughlai starters.",
        "avg_for_two": 58000,
        "min_order": 19900,
        "names": [
            "Deccan Handi", "Charminar Dum", "Kesar Pot Biryani", "Nawabi Dastarkhwan",
            "Saffron Pot", "Biryani Baithak", "Royal Dum Works", "Zafran Biryani Co.",
        ],
        "categories": [
            ("Handi Biryanis", [
                ("Hyderabadi Chicken Dum Biryani", "Layered saffron basmati with spiced chicken.", 36000, False, True, "hyderabadi-chicken-biryani.jpg"),
                ("Mutton Dum Biryani", "Slow-steamed goat biryani with fried onions.", 44000, False, True, "mutton-biryani.jpg"),
                ("Subz Zafrani Biryani", "Seasonal vegetables sealed in aromatic rice.", 28000, True, False, "vegetable-biryani.jpg"),
                ("Tikka Chicken Biryani", "Charred boneless chicken layered with rice.", 38500, False, False, "hyderabadi-chicken-biryani.jpg"),
                ("Cumin Ghee Rice", "Light ghee-tossed long-grain basmati.", 18000, True, False, "jeera-rice.jpg"),
                ("Paneer Dum Biryani", "Spiced cottage cheese cubes in saffron rice.", 30500, True, False, "vegetable-biryani.jpg"),
            ]),
            ("Kebabs & Sweets", [
                ("Tandoori Leg Quarter", "Smoky marinated chicken leg with pickled onion.", 22500, False, False, "tandoori-chicken.jpg"),
                ("Malai Paneer Skewers", "Soft grilled paneer finished with chaat spice.", 29000, True, False, "paneer-tikka.jpg"),
                ("Minced Seekh Kebab", "Herb-packed skewers straight from the coal pit.", 33000, False, False, "chicken-seekh-kebab.jpg"),
                ("Warm Gulab Jamun", "Rosewater syrup dumplings with green cardamom.", 14000, True, True, "gulab-jamun.jpg"),
                ("Chilled Rasmalai", "Saffron pistachio soaked chenna discs.", 17500, True, False, "rasmalai.jpg"),
                ("Alphonso Mango Lassi", "Thick mango yogurt churn with cardamom.", 13500, True, False, "mango-lassi.jpg"),
            ]),
        ],
    },
    {
        "cuisine": "South Indian",
        "is_pure_veg": True,
        "cover": "masala-dosa.jpg",
        "desc": "Fermented batter dosas, fluffy steamed idlis, crisp vadas, and filter coffee.",
        "avg_for_two": 31000,
        "min_order": 9900,
        "names": [
            "Filter & Tiffin", "Malgudi Dosa House", "Ghee Roast Corner", "Udupi Darshini",
            "Brass Tumbler Cafe", "Tamarind Leaf", "Sambar Stories", "Kaveri Tiffins",
        ],
        "categories": [
            ("Dosas & Uttapam", [
                ("Classic Masala Dosa", "Golden crisp crepe with spiced potato filling.", 11500, True, True, "masala-dosa.jpg"),
                ("Ghee Roast Dosa", "Crisp cone dosa finished with pure cow ghee.", 13500, True, True, "masala-dosa.jpg"),
                ("Mysore Masala Dosa", "Spicy red chutney smeared crisp dosa.", 14000, True, False, "masala-dosa.jpg"),
                ("Onion Tomato Uttapam", "Thick savoury pancake topped with fresh onions.", 12500, True, False, "uttapam.jpg"),
                ("Podi Uttapam", "Dusted with roasted lentil gunpowder and ghee.", 13500, True, False, "uttapam.jpg"),
                ("Paper Roast Dosa", "Extra thin crisp fermented rice crepe.", 12000, True, False, "masala-dosa.jpg"),
            ]),
            ("Idli, Vada & Brews", [
                ("Soft Steamed Idli (3 pcs)", "Served hot with drumstick sambar and chutney.", 8000, True, True, "idli-sambar.jpg"),
                ("Medu Vada (2 pcs)", "Crispy golden lentil doughnuts with chutney.", 9000, True, False, "vada-sambar.jpg"),
                ("Idli Vada Plate", "Two idlis paired with one crisp medu vada.", 10500, True, True, "idli-sambar.jpg"),
                ("Ghee Podi Idli", "Tossed in house spice powder and ghee.", 12000, True, False, "idli-sambar.jpg"),
                ("Degree Filter Coffee", "Frothed chicory-blend South Indian coffee.", 6000, True, True, "filter-coffee.jpg"),
                ("Ginger Masala Chai", "Simmered milk tea with crushed ginger.", 5500, True, False, "masala-chai.jpg"),
            ]),
        ],
    },
    {
        "cuisine": "Chinese, Asian",
        "is_pure_veg": False,
        "cover": "manchurian.jpg",
        "desc": "High-flame wok bowls, hand-folded momos, and bold Indo-Chinese sauces.",
        "avg_for_two": 47000,
        "min_order": 14900,
        "names": [
            "Bamboo Wok", "Red Lantern Kitchen", "Steamer & Soy", "Wok Toss Express",
            "Momo Alley", "Dragon Flame Wok", "Scallion House", "Sesame & Chilli",
        ],
        "categories": [
            ("Momos & Starters", [
                ("Steamed Veg Momos", "Thin-skin dumplings with fiery red chutney.", 15500, True, True, "veg-momos.jpg"),
                ("Chicken Steamed Momos", "Juicy ginger-scallion minced dumplings.", 18500, False, True, "veg-momos.jpg"),
                ("Chilli Garlic Momos", "Pan-tossed crisp momos in spicy sauce.", 21000, True, False, "veg-momos.jpg"),
                ("Veg Manchurian Dry", "Crisp veggie dumplings in ginger soy glaze.", 20000, True, True, "manchurian.jpg"),
                ("Gobi Manchurian", "Crispy cauliflower florets tossed in scallions.", 19000, True, False, "manchurian.jpg"),
                ("Pepper Chilli Chicken", "Wok-seared chicken with bell peppers.", 25500, False, False, "chicken-tikka.jpg"),
            ]),
            ("Rice Bowls & Sides", [
                ("Classic Veg Fried Rice", "Smoky jasmine rice with fresh veggies.", 20500, True, True, "fried-rice.jpg"),
                ("Schezwan Fried Rice", "Spicy house chilli-garlic fried rice.", 22500, True, False, "fried-rice.jpg"),
                ("Chicken Fried Rice", "Soy-tossed rice with shredded chicken.", 25000, False, False, "fried-rice.jpg"),
                ("Egg Fried Rice", "Fluffy rice scrambled with egg and scallions.", 21500, False, False, "fried-rice.jpg"),
                ("Manchurian Rice Bowl", "Gravy Manchurian served over garlic rice.", 26500, True, False, "manchurian.jpg"),
                ("Chilli Salted Fries", "Crisp fries tossed with Asian chilli dust.", 14500, True, False, "french-fries.jpg"),
            ]),
        ],
    },
    {
        "cuisine": "Italian, Pizza",
        "is_pure_veg": False,
        "cover": "margherita-pizza.jpg",
        "desc": "Wood-fired sourdough pies, crushed San Marzano sauces, and fresh basil pasta.",
        "avg_for_two": 74000,
        "min_order": 24900,
        "names": [
            "Crust & Basil", "Stone Oven Pizzeria", "Napoli Table", "Firebrick Kitchen",
            "Trattoria Verde", "Flour & Flame", "Olive Branch Pizza", "Dough Lab",
        ],
        "categories": [
            ("Wood-Fired Pizzas", [
                ("Margherita Sourdough", "Crushed tomato, fresh mozzarella, sweet basil.", 31000, True, True, "margherita-pizza.jpg"),
                ("Classic Pepperoni", "Crisp pepperoni curls with bubbling cheese.", 45000, False, True, "pepperoni-pizza.jpg"),
                ("Smoked Paneer Pie", "Tandoor paneer, red onion, oregano.", 38000, True, False, "margherita-pizza.jpg"),
                ("Spicy Chicken Pizza", "Roast chicken tikka, jalapeños, mozzarella.", 43000, False, False, "pepperoni-pizza.jpg"),
                ("Garden Farmhouse Pizza", "Peppers, olives, sweet corn, mozzarella.", 36000, True, False, "margherita-pizza.jpg"),
                ("Garlic Basil Flatbread", "Crisp herb crust brushed with garlic oil.", 16500, True, False, "garlic-naan.jpg"),
            ]),
            ("Pasta, Sides & Dessert", [
                ("Penne Arrabbiata", "Spicy crushed tomato sauce with fresh basil.", 28500, True, True, "penne-pasta.jpg"),
                ("Creamy Alfredo Penne", "Roasted garlic and parmesan cream sauce.", 30500, True, False, "penne-pasta.jpg"),
                ("Chicken Pesto Penne", "Basil pesto tossed with grilled chicken.", 35000, False, False, "penne-pasta.jpg"),
                ("Rosemary Herb Fries", "Golden salted fries with fresh rosemary.", 14500, True, False, "french-fries.jpg"),
                ("Dark Walnut Brownie", "Rich baked cocoa brownie square.", 18500, True, False, "chocolate-brownie.jpg"),
                ("Chilled Iced Coffee", "Strong espresso shaken with cold milk.", 14500, True, False, "cold-coffee.jpg"),
            ]),
        ],
    },
    {
        "cuisine": "Burgers, Fast Food",
        "is_pure_veg": False,
        "cover": "smash-burger.jpg",
        "desc": "Flat-top smashed burgers, crisp fried chicken fillets, loaded fries, and shakes.",
        "avg_for_two": 50000,
        "min_order": 14900,
        "names": [
            "Patty & Press", "Brioche District", "Smashyard Burgers", "Bun Society",
            "Grillstop Kitchen", "Double Stack Co.", "Crispy & Co.", "Burger Bench",
        ],
        "categories": [
            ("Burgers", [
                ("Double Cheese Smash", "Twin seared patties with melted cheddar.", 28500, False, True, "smash-burger.jpg"),
                ("Crispy Chicken Fillet", "Spiced fried chicken with tangy slaw.", 23500, False, True, "smash-burger.jpg"),
                ("Aloo Crunch Burger", "Herbed potato patty in toasted brioche.", 16500, True, False, "smash-burger.jpg"),
                ("Grilled Paneer Burger", "Tikka-spiced paneer with mint mayo.", 22500, True, False, "smash-burger.jpg"),
                ("Smoky BBQ Melt", "Caramelised onions and double cheese.", 30500, False, False, "smash-burger.jpg"),
                ("Classic Chicken Wrap", "Flaky paratha roll with smoky chicken.", 20500, False, False, "kathi-roll.jpg"),
            ]),
            ("Fries & Shakes", [
                ("Salted Golden Fries", "Double-fried crispy potato strips.", 11500, True, True, "french-fries.jpg"),
                ("Peri Peri Fries", "Tangy chilli-garlic seasoned fries.", 14000, True, True, "french-fries.jpg"),
                ("Cheesy Cheddar Fries", "Warm cheese sauce over crisp fries.", 18500, True, False, "french-fries.jpg"),
                ("Espresso Cold Coffee", "Blended chilled coffee milkshake.", 13500, True, False, "cold-coffee.jpg"),
                ("Mango Thick Shake", "Alphonso mango churned thick and cold.", 15500, True, False, "mango-lassi.jpg"),
                ("Warm Fudge Brownie", "Dense dark cocoa square.", 16500, True, False, "chocolate-brownie.jpg"),
            ]),
        ],
    },
    {
        "cuisine": "Street Food, North Indian",
        "is_pure_veg": True,
        "cover": "pani-puri.jpg",
        "desc": "Tangy chaats, butter-loaded pav bhaji, fluffy chole bhature, and cutting chai.",
        "avg_for_two": 27000,
        "min_order": 9900,
        "names": [
            "Chowk Chaat Wala", "Bazaar Bites", "Pav & Puri House", "Tamarind Cart",
            "Gali Tadka", "Old Market Chaat", "Chutney Lane", "Puri Express",
        ],
        "categories": [
            ("Chaats & Street Plates", [
                ("Crispy Pani Puri (8 pcs)", "Semolina puffs with chilled mint water.", 10500, True, True, "pani-puri.jpg"),
                ("Loaded Samosa Chaat", "Crushed samosa with chickpeas and curd.", 13500, True, True, "samosa-chaat.jpg"),
                ("Aloo Tikki Chaat", "Seared potato patties with sweet tamarind.", 14500, True, False, "aloo-tikki.jpg"),
                ("Amritsari Chole Bhature", "Fluffy fried bread with spiced chickpeas.", 18500, True, True, "chole-bhature.jpg"),
                ("Butter Pav Bhaji", "Slow-mashed veggie curry with toasted pav.", 16500, True, True, "pav-bhaji.jpg"),
                ("Mumbai Vada Pav", "Spiced potato fritter in garlic chutney bun.", 8000, True, False, "vada-pav.jpg"),
            ]),
            ("Parathas, Drinks & Sweets", [
                ("Stuffed Aloo Paratha", "Whole-wheat griddle bread with pickle.", 11500, True, False, "aloo-paratha.jpg"),
                ("Hara Bhara Bites", "Crisp green pea and spinach medallions.", 16000, True, False, "hara-bhara-kebab.jpg"),
                ("Cutting Masala Chai", "Fresh ginger-clove Assam milk tea.", 5500, True, True, "masala-chai.jpg"),
                ("Sweet Mango Lassi", "Chilled yogurt blended with ripe mango.", 12000, True, False, "mango-lassi.jpg"),
                ("Hot Gulab Jamun (2 pcs)", "Cardamom syrup milk dumplings.", 11500, True, False, "gulab-jamun.jpg"),
                ("Chilled Rasmalai", "Saffron pistachio milk chenna discs.", 14500, True, False, "rasmalai.jpg"),
            ]),
        ],
    },
    {
        "cuisine": "Coastal, South Indian",
        "is_pure_veg": False,
        "cover": "fish-curry.jpg",
        "desc": "Tangy kokum fish curries, black-pepper roasts, coconut stews, and ghee rice.",
        "avg_for_two": 78000,
        "min_order": 24900,
        "names": [
            "Kokum & Coconut", "Backwater Kitchen", "Karavali Spice", "Malabar Verandah",
            "Sea Salt & Curry Leaf", "Tellicherry Pot", "Shoreline Mess", "Mangalore Table",
        ],
        "categories": [
            ("Coastal Curries", [
                ("Malabar Fish Curry", "Tangy tamarind-coconut kingfish gravy.", 41000, False, True, "fish-curry.jpg"),
                ("Raw Mango Fish Masala", "Coastal fish simmered in coconut milk.", 43000, False, False, "fish-curry.jpg"),
                ("Pepper Chicken Roast", "Shallots, curry leaf, cracked black pepper.", 34500, False, True, "rogan-josh.jpg"),
                ("Lamb Pepper Masala", "Slow-braised spiced mutton curry.", 46000, False, False, "rogan-josh.jpg"),
                ("Coconut Veg Stew", "Mild ginger-coconut vegetable curry.", 27500, True, False, "palak-paneer.jpg"),
                ("Tempered Coastal Dal", "Garlic and curry-leaf finished lentils.", 22500, True, False, "dal-makhani.jpg"),
            ]),
            ("Rice & Tiffin Sides", [
                ("Aromatic Ghee Rice", "Basmati tossed with cumin and ghee.", 18500, True, False, "jeera-rice.jpg"),
                ("Malabar Chicken Biryani", "Fragrant short-grain dum biryani.", 37500, False, True, "hyderabadi-chicken-biryani.jpg"),
                ("Coastal Veg Biryani", "Spiced herb vegetable rice with raita.", 28500, True, False, "vegetable-biryani.jpg"),
                ("Crisp Masala Dosa", "Golden fermented dosa with potato.", 13500, True, False, "masala-dosa.jpg"),
                ("Soft Idli Plate", "Steamed idlis served with sambar.", 9500, True, False, "idli-sambar.jpg"),
                ("South Filter Coffee", "Classic brass-brewed coffee.", 7000, True, False, "filter-coffee.jpg"),
            ]),
        ],
    },
    {
        "cuisine": "Rolls, North Indian",
        "is_pure_veg": False,
        "cover": "kathi-roll.jpg",
        "desc": "Flaky lachha paratha wraps packed with charred kebabs, chutney, and lime onions.",
        "avg_for_two": 34000,
        "min_order": 9900,
        "names": [
            "Park Street Rolls", "Wrap & Roll Co.", "Lachha Station", "Kathi Junction",
            "Flame Wrap Kitchen", "Kolkata Roll House", "Paratha Roll Club", "Mint & Roll",
        ],
        "categories": [
            ("Kathi Rolls", [
                ("Double Chicken Tikka Roll", "Charred chicken tikka with lime onions.", 21500, False, True, "kathi-roll.jpg"),
                ("Egg Chicken Kathi Roll", "Flaky egg paratha wrapped with chicken.", 23500, False, True, "kathi-roll.jpg"),
                ("Smoked Paneer Roll", "Grilled paneer tikka with mint chutney.", 19000, True, True, "kathi-roll.jpg"),
                ("Mutton Seekh Roll", "Juicy spiced skewer wrapped crisp.", 24500, False, False, "kathi-roll.jpg"),
                ("Masala Aloo Roll", "Spiced potato filling in crisp lachha wrap.", 13000, True, False, "kathi-roll.jpg"),
                ("Hara Bhara Kebab Roll", "Green pea patty wrapped with curd dip.", 16500, True, False, "hara-bhara-kebab.jpg"),
            ]),
            ("Snacks & Beverages", [
                ("Tandoori Chicken Plate", "Half smoky bone-in tandoori chicken.", 35000, False, False, "tandoori-chicken.jpg"),
                ("Peri Peri Fries", "Spiced crisp potato fries.", 12500, True, False, "french-fries.jpg"),
                ("Aloo Paratha Plate", "Stuffed paratha served with pickle.", 12500, True, False, "aloo-paratha.jpg"),
                ("Samosa Chaat Bowl", "Tangy chickpea chaat snack.", 13000, True, False, "samosa-chaat.jpg"),
                ("Spiced Masala Chai", "Warm ginger-cardamom brewed tea.", 6500, True, False, "masala-chai.jpg"),
                ("Bottled Cold Coffee", "Sweet chilled coffee shake.", 11500, True, False, "cold-coffee.jpg"),
            ]),
        ],
    },
    {
        "cuisine": "North Indian, Punjabi",
        "is_pure_veg": True,
        "cover": "dal-makhani.jpg",
        "desc": "Amritsari chole, slow-simmered black dal, paneer curries, and stuffed parathas.",
        "avg_for_two": 52000,
        "min_order": 16900,
        "names": [
            "Amritsar Haveli", "Pind Tadka", "Kulcha & Dal", "Lassi Junction",
            "Ghar Ka Tadka", "Sarson Kitchen", "Chole & Cream", "Desi Butter House",
        ],
        "categories": [
            ("Punjabi Curries", [
                ("Amritsari Chole Bhature", "Spiced chickpeas with two fluffy bhature.", 20500, True, True, "chole-bhature.jpg"),
                ("Overnight Dal Makhani", "Creamy slow-cooked whole urad lentils.", 26000, True, True, "dal-makhani.jpg"),
                ("Punjabi Palak Paneer", "Fresh spinach puree with house paneer.", 28000, True, False, "palak-paneer.jpg"),
                ("Paneer Tikka Masala", "Tandoor paneer in spiced tomato gravy.", 30500, True, False, "paneer-tikka.jpg"),
                ("Stuffed Aloo Tikki", "Griddle-seared patties with chutneys.", 16000, True, False, "aloo-tikki.jpg"),
                ("Hara Bhara Kebab", "Spinach and roasted pea medallions.", 20500, True, False, "hara-bhara-kebab.jpg"),
            ]),
            ("Parathas, Breads & Lassi", [
                ("Aloo Paratha with Pickle", "Whole-wheat stuffed flatbread.", 12000, True, True, "aloo-paratha.jpg"),
                ("Garlic Naan", "Clay-oven bread brushed with garlic butter.", 7500, True, False, "garlic-naan.jpg"),
                ("Butter Naan", "Soft blistered leavened naan.", 6000, True, False, "butter-naan.jpg"),
                ("Tandoori Roti", "Crisp whole-wheat flatbread.", 4500, True, False, "tandoori-roti.jpg"),
                ("Jeera Basmati Rice", "Steamed cumin-tempered rice.", 17000, True, False, "jeera-rice.jpg"),
                ("Patiala Mango Lassi", "Rich churned Alphonso mango curd drink.", 13500, True, True, "mango-lassi.jpg"),
            ]),
        ],
    },
    {
        "cuisine": "Desserts, Bakery",
        "is_pure_veg": True,
        "cover": "chocolate-cake.jpg",
        "desc": "Dark chocolate truffle cakes, gooey walnut brownies, mithai, and chilled coffees.",
        "avg_for_two": 39000,
        "min_order": 12900,
        "names": [
            "Cocoa & Cardamom", "Velvet Crumb", "Brownie Bar", "Mithai Modern",
            "Whisk & Oven", "Sugar Hearth", "Dark Ganache Co.", "Sweet Tin Bakery",
        ],
        "categories": [
            ("Cakes & Brownies", [
                ("Chocolate Truffle Slice", "Moist cocoa sponge with dark ganache.", 20500, True, True, "chocolate-cake.jpg"),
                ("Walnut Fudge Brownie", "Rich dark chocolate baked square.", 16000, True, True, "chocolate-brownie.jpg"),
                ("Caramel Swirl Brownie", "Gooey brownie finished with sea salt.", 18000, True, False, "chocolate-brownie.jpg"),
                ("Double Cocoa Pastry", "Layered dark chocolate mousse slice.", 22500, True, False, "chocolate-cake.jpg"),
                ("Brownie Box (4 pcs)", "Sharing pack of fudgy dark brownies.", 56000, True, False, "chocolate-brownie.jpg"),
                ("Mini Celebration Cake", "Half-pound chocolate truffle cake.", 48000, True, False, "chocolate-cake.jpg"),
            ]),
            ("Indian Sweets & Brews", [
                ("Saffron Rasmalai (3 pcs)", "Chilled reduced milk chenna discs.", 19000, True, True, "rasmalai.jpg"),
                ("Rose Gulab Jamun (4 pcs)", "Soft dumplings in cardamom syrup.", 17500, True, True, "gulab-jamun.jpg"),
                ("Iced Mocha Coffee", "Espresso shaken over milk and cocoa.", 15000, True, False, "cold-coffee.jpg"),
                ("Classic Cold Coffee", "Smooth chilled espresso cream blend.", 13500, True, False, "cold-coffee.jpg"),
                ("Mango Lassi Cup", "Chilled sweet Alphonso yogurt drink.", 14500, True, False, "mango-lassi.jpg"),
                ("Ginger Masala Chai", "Warm aromatic milk tea.", 8500, True, False, "masala-chai.jpg"),
            ]),
        ],
    },
    {
        "cuisine": "Healthy, North Indian",
        "is_pure_veg": True,
        "cover": "palak-paneer.jpg",
        "desc": "Balanced vegetarian meal bowls, grilled skewers, lentil boxes, and light rotis.",
        "avg_for_two": 45000,
        "min_order": 14900,
        "names": [
            "Daily Grain Bowl", "Pure Plate Kitchen", "Fresh Fork Bowls", "Wholesome Tiffin",
            "Green Spoon Co.", "Millet & Mint", "Clean Curry House", "Balance Box",
        ],
        "categories": [
            ("Balanced Bowls", [
                ("Palak Paneer Rice Bowl", "Spinach paneer over steamed jeera rice.", 26500, True, True, "palak-paneer.jpg"),
                ("Dal Makhani Meal Box", "Black lentils paired with two rotis.", 25500, True, True, "dal-makhani.jpg"),
                ("Herb Veg Biryani Bowl", "Light vegetable dum rice with raita.", 25000, True, False, "vegetable-biryani.jpg"),
                ("Chole Protein Bowl", "Spiced chickpeas with cumin basmati.", 21500, True, False, "chole-bhature.jpg"),
                ("Steamed Idli Box (4 pcs)", "Soft rice cakes with fresh sambar.", 11000, True, False, "idli-sambar.jpg"),
                ("Grilled Paneer Bowl", "Smoked cottage cheese with fresh greens.", 28000, True, True, "paneer-tikka.jpg"),
            ]),
            ("Light Sides & Drinks", [
                ("Hara Bhara Kebab (6 pcs)", "Pan-seared spinach and pea patties.", 20000, True, False, "hara-bhara-kebab.jpg"),
                ("Fresh Veg Uttapam", "Fermented savoury veggie pancake.", 13000, True, False, "uttapam.jpg"),
                ("Steamed Veg Momos", "Light steamed vegetable dumplings.", 15000, True, False, "veg-momos.jpg"),
                ("Whole Wheat Roti (2 pcs)", "Light clay-oven rotis.", 6500, True, False, "tandoori-roti.jpg"),
                ("Cumin Jeera Rice", "Fluffy long-grain basmati.", 16000, True, False, "jeera-rice.jpg"),
                ("Fresh Mango Lassi", "House-set curd blended with mango.", 13000, True, False, "mango-lassi.jpg"),
            ]),
        ],
    },
]


def seed_bulk():
    app = create_app()
    with app.app_context():
        created_rest = 0
        created_dish = 0
        created_addons = 0

        existing_rest_slugs = {r.slug: r for r in Restaurant.query.all()}
        area_idx = 0

        for tpl_idx, tpl in enumerate(CUISINE_TEMPLATES):
            for name_idx, name in enumerate(tpl["names"]):
                slug = slugify(name)
                area = AREAS[area_idx % len(AREAS)]
                area_idx += 1

                if slug in existing_rest_slugs:
                    rest = existing_rest_slugs[slug]
                else:
                    price_shift = ((tpl_idx + name_idx) % 5 - 2) * 1000
                    del_time = 19 + ((tpl_idx * 3 + name_idx * 5) % 21)
                    del_fee = 0 if (name_idx % 4 == 0) else (1500 + ((tpl_idx + name_idx) % 4) * 500)
                    rest = Restaurant(
                        name=name,
                        slug=slug,
                        description=tpl["desc"],
                        cuisine=tpl["cuisine"],
                        area=area,
                        city="Bengaluru",
                        cover_image=IMG + tpl["cover"],
                        logo_image=IMG + tpl["cover"],
                        delivery_time_mins=del_time,
                        delivery_fee_paise=del_fee,
                        min_order_paise=tpl["min_order"],
                        avg_for_two_paise=max(22000, tpl["avg_for_two"] + price_shift * 2),
                        opening_time="11:00" if tpl_idx != 2 else "07:30",
                        closing_time="23:00",
                        is_open=True,
                        is_pure_veg=tpl["is_pure_veg"],
                        is_featured=(name_idx == 0),
                        is_active=True,
                    )
                    db.session.add(rest)
                    db.session.flush()
                    existing_rest_slugs[slug] = rest
                    created_rest += 1

                existing_cats = {c.slug: c for c in Category.query.filter_by(restaurant_id=rest.id).all()}
                existing_dishes = {d.slug for d in Dish.query.filter_by(restaurant_id=rest.id).all()}

                for c_idx, (cat_name, dishes_list) in enumerate(tpl["categories"], start=1):
                    c_slug = slugify(cat_name)
                    cat = existing_cats.get(c_slug)
                    if cat is None:
                        cat = Category(restaurant_id=rest.id, name=cat_name, slug=c_slug, sort_order=c_idx)
                        db.session.add(cat)
                        db.session.flush()
                        existing_cats[c_slug] = cat

                    for d_idx, (d_name, d_desc, d_price, is_veg, is_best, img_file) in enumerate(dishes_list, start=1):
                        d_slug = slugify(d_name)
                        if d_slug in existing_dishes:
                            continue
                        adjusted_price = max(4000, d_price + ((name_idx % 4 - 1) * 500))
                        dish = Dish(
                            restaurant_id=rest.id,
                            category_id=cat.id,
                            name=d_name,
                            slug=d_slug,
                            description=d_desc,
                            price_paise=adjusted_price,
                            image_url=IMG + img_file,
                            is_veg=is_veg,
                            is_bestseller=is_best,
                            is_available=True,
                            prep_time_mins=14 + ((d_idx + name_idx) % 4) * 5,
                            sort_order=d_idx,
                        )
                        db.session.add(dish)
                        db.session.flush()
                        existing_dishes.add(d_slug)
                        created_dish += 1

                        # Add one compact customizable option group per dish for fast bulk performance
                        grp = DishAddonGroup(
                            dish_id=dish.id,
                            name="Add extras",
                            is_required=False,
                            min_select=0,
                            max_select=2,
                            sort_order=1,
                        )
                        db.session.add(grp)
                        db.session.flush()
                        if "dosa" in d_name.lower() or "idli" in d_name.lower():
                            opts = [("Extra ghee", 2500), ("Extra chutney", 2000)]
                        elif "pizza" in d_name.lower() or "burger" in d_name.lower() or "pasta" in d_name.lower():
                            opts = [("Extra cheese", 4500), ("Garlic dip", 2500)]
                        elif "momo" in d_name.lower() or "fried rice" in d_name.lower() or "manchurian" in d_name.lower():
                            opts = [("Extra chilli oil", 2000), ("Schezwan dip", 2500)]
                        else:
                            opts = [("Mint chutney", 2000), ("Extra butter", 2500)]
                        for o_idx, (o_name, o_price) in enumerate(opts, start=1):
                            db.session.add(DishAddon(group_id=grp.id, name=o_name, price_paise=o_price, is_veg=True, sort_order=o_idx))
                            created_addons += 1

            db.session.commit()

        print(
            f"Bulk seed complete: +{created_rest} restaurants, +{created_dish} dishes, +{created_addons} add-ons. "
            f"TOTALS: {Restaurant.query.count()} restaurants, {Dish.query.count()} dishes, {DishAddon.query.count()} add-ons."
        )


if __name__ == "__main__":
    seed_bulk()
