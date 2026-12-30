# Zafra — Full-Stack Multi-Restaurant Food Ordering Platform

**Zafra** is an original, multi-page full-stack food ordering web application built with **Python, Flask, Blueprints, SQLAlchemy, Alembic (`Flask-Migrate`), Flask-Login, Flask-WTF (CSRF), Flask-Limiter, HTML5/Jinja2, CSS3, Vanilla JavaScript, and GSAP**.

Local development runs on **SQLite** (`zafra.db`). Production switches to **Supabase PostgreSQL** by setting a single `DATABASE_URL` environment variable and running `flask db upgrade`.

---

## Key Features

### Customer Experience
- Animated splash screen (`/`) and 3-step swipeable onboarding (`/onboarding/1`–`/onboarding/3`).
- Multi-page restaurant discovery across **12 kitchens and 156 dishes** with cuisine chips, real backend search, multi-filter (cuisine, pure veg/non-veg, price band, rating, delivery time), sorting, and pagination.
- Dish customization popup supporting required & optional add-on groups, live add-on price preview, and special instructions.
- Persistent **database-backed cart** enforcing the **one-restaurant-per-cart rule** with explicit confirmation dialog before replacing items.
- Centralized server-side pricing engine using **integer paise** (no floating-point money math).
- Coupons & offers with server validation (expiry, usage limit, minimum order, restaurant scope).
- Checkout with saved addresses, **Cash on Delivery**, and clearly labelled **Mock Online Payment** simulation (idempotent, supports success, failure, and retry).
- Complete order lifecycle with `OrderStatusHistory`, order tracking timeline (polling `/api/orders/<id>`), cancellation rules, order history pagination, reorder, and **verified ratings** allowed only after delivery (one rating per delivered order).
- Saved addresses CRUD, favourites, profile editing, and help/support ticket submission.

### Restaurant Owner Console
- Separate dark-sidebar partner console strictly protected by `@owner_required` and object-level ownership checks.
- Dashboard KPIs: total orders, today's orders, active/pending orders, completed-order revenue, best-selling dishes, menu availability, and recent orders.
- Menu management: add/edit/delete dishes, toggle availability, create categories, and manage add-on groups.
- Order management: filter orders by status, inspect line-item snapshots, and advance valid status transitions with kitchen notes.

---

## Demo Credentials (Development Seed Only)

| Role | Email | Password | Scope |
|------|-------|----------|-------|
| Customer | `customer@zafra.demo` | `Customer@2026` | Full customer account with saved addresses, orders & favourites |
| Customer 2 | `rohan@zafra.demo` | `Customer@2026` | Secondary customer account |
| Restaurant Owner | `owner@zafra.demo` | `Owner@2026` | Manages **Bhatti 14** only |
| Restaurant Owner 2 | `nizam.owner@zafra.demo` | `Owner@2026` | Manages **Nizam Dum House** only |

Sample coupons: `WELCOME100`, `ZAFRA20`, `BHATTI50`, `FEAST15`.

---

## Business Rules

1. **Money & Tax**: Every financial value is stored as integer **paise** (`₹149.50 = 14950`). Menu prices are **tax-exclusive**; configurable `TAX_RATE_BPS` (default `500` = **5% GST**) applies to food subtotal + add-ons after coupon discounts.
2. **Single-Restaurant Cart**: A cart holds dishes from one restaurant at a time. Adding from another restaurant returns HTTP `409` (`restaurant_conflict`) until the customer explicitly confirms replacement.
3. **Price Snapshots**: `OrderItem` and `OrderItemAddon` snapshot dish names, add-on names, and unit prices at checkout so future menu edits never alter historical orders.
4. **Order Status Transitions**:
   - `placed` → `confirmed`, `cancelled`
   - `confirmed` → `preparing`, `cancelled`
   - `preparing` → `ready_for_pickup`, `cancelled`
   - `ready_for_pickup` → `out_for_delivery`
   - `out_for_delivery` → `delivered`
   - Customers can cancel only while `placed` or `confirmed`.
5. **Ratings**: Allowed only after an order reaches `delivered`, limited to one rating per delivered order. Restaurant `avg_rating` and `rating_count` are computed strictly from real `ratings` records.
6. **Roles**: Public registration always creates a `customer` role. Owner accounts are provisioned only via `scripts/seed.py` or authorized administrative scripts.
7. **Simulated Services**: Mock Online Payment never collects real card details and never charges money. Tracking reflects real database order statuses updated by owners — rider GPS coordinates are not simulated as real tracking.

---

## Project Structure

```text
├── app/
│   ├── __init__.py          # Application factory, Blueprint registration, errors, filters
│   ├── extensions.py        # SQLAlchemy, Migrate, LoginManager, CSRFProtect, Limiter
│   ├── models/              # 21 normalized ORM tables
│   ├── auth/                # /register, /login, /logout
│   ├── customer/            # /, /onboarding/<n>, /home, /search, /offers, /favourites, /addresses, /profile, /help
│   ├── restaurants/         # /restaurants, /restaurants/<id>, /restaurants/<id>/menu
│   ├── cart/                # /cart, /checkout
│   ├── payments/            # /payment/mock/<order_id>
│   ├── orders/              # /orders, /orders/<id>, /orders/success/<id>, /orders/tracking/<id>
│   ├── owner/               # /owner/dashboard, /owner/menu, /owner/orders
│   ├── api/                 # JSON REST endpoints under /api/*
│   ├── services/            # Centralized pricing, cart, order, payment, restaurant & owner logic
│   ├── utils/               # Formatting, validation, decorators
│   ├── templates/           # Jinja2 multi-page templates & reusable components
│   └── static/              # CSS, vanilla JS, dish photos & local fallback SVG
├── migrations/              # Alembic migration scripts
├── scripts/seed.py          # Reproducible idempotent development seed
├── tests/                   # Isolated pytest test suite
├── config.py
├── run.py
├── requirements.txt
└── .env.example
```

---

## Local Setup (SQLite)

1. **Create and activate a virtual environment**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```
3. **Configure `.env`**
   Copy `.env.example` to `.env` and set a strong random `SECRET_KEY`. Default local database:
   ```env
   FLASK_ENV=development
   SECRET_KEY=replace-with-a-long-random-secret
   DATABASE_URL=sqlite:///zafra.db
   SESSION_COOKIE_SECURE=false
   TAX_RATE_BPS=500
   ```
4. **Apply migrations**
   ```powershell
   $env:FLASK_APP="run.py"
   flask db upgrade
   ```
   (On macOS/Linux: `FLASK_APP=run.py flask db upgrade`)
5. **Load seed data (idempotent)**
   ```bash
   python scripts/seed.py
   python scripts/seed_bulk.py
   ```
   `seed.py` loads 12 flagship kitchens (156 dishes), demo accounts, coupons, sample orders, and genuine ratings. `seed_bulk.py` expands the catalog to **108 restaurants, 1,308 dishes, and 2,937 add-ons** across 12 cuisines and 24 Bengaluru neighbourhoods.
6. **Start the server**
   ```bash
   python run.py
   ```
   Visit `http://127.0.0.1:5000` (splash) or `http://127.0.0.1:5000/home`.

---

## Running Tests

```bash
pytest -v
```

Tests run against an isolated in-memory SQLite database and never modify `zafra.db`.

---

## Switching to Supabase PostgreSQL

1. Open your Supabase project → **Project Settings → Database → Connection string**.
2. Select **URI** using the **Session Pooler** (port `5432`, IPv4 compatible) and ensure `?sslmode=require` is included.
3. URL-encode special characters in your database password (for example `@` → `%40`).
4. Update `.env`:
   ```env
   FLASK_ENV=production
   SECRET_KEY=<long-random-secret>
   DATABASE_URL=postgresql+psycopg://postgres.<project-ref>:<url-encoded-password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
   SESSION_COOKIE_SECURE=true
   ```
5. Run Alembic migrations against Supabase:
   ```bash
   FLASK_APP=run.py flask db upgrade
   ```
6. Optionally load demo seed data (only for staging/demo):
   ```bash
   python scripts/seed.py
   ```
7. Verify connectivity with:
   ```bash
   python -c "from app import create_app; from app.extensions import db; app=create_app(); app.app_context().push(); print(db.session.execute(db.text('SELECT 1')).scalar())"
   ```

---

## Complete Route List

**Customer pages**: `/`, `/onboarding/1`, `/onboarding/2`, `/onboarding/3`, `/register`, `/login`, `/logout`, `/home`, `/restaurants`, `/restaurants/<id>`, `/restaurants/<id>/menu`, `/search`, `/offers`, `/cart`, `/checkout`, `/payment/mock/<order_id>`, `/orders/success/<order_id>`, `/orders/tracking/<order_id>`, `/orders`, `/orders/<order_id>`, `/favourites`, `/addresses`, `/profile`, `/help`.

**Owner pages**: `/owner/dashboard`, `/owner/menu`, `/owner/menu/add`, `/owner/menu/<id>/edit`, `/owner/orders`, `/owner/orders/<id>`.

**REST APIs (`/api/*`)**: `/auth/register`, `/auth/login`, `/auth/logout`, `/restaurants`, `/restaurants/<id>`, `/restaurants/<id>/menu`, `/dishes/<id>`, `/search`, `/cart`, `/cart/items`, `/cart/items/<id>`, `/coupons/validate`, `/coupons`, `/addresses`, `/addresses/<id>`, `/orders`, `/orders/<id>`, `/orders/<id>/cancel`, `/orders/<id>/reorder`, `/orders/<id>/rating`, `/payments/mock`, `/favourites`, `/favourites/<restaurant_id>`, `/support/tickets`, `/owner/dashboard`, `/owner/orders`, `/owner/orders/<id>/status`, `/owner/dishes`, `/owner/dishes/<id>`.

---

## Photography & Attribution

Dish and restaurant cover photos stored locally in `app/static/images/dishes/` are real food photographs sourced from free-licence Wikimedia Commons and Openverse collections and cropped locally to `960×720` JPEGs. A local fallback SVG (`app/static/images/fallback-dish.svg`) handles missing images gracefully.

## Deployment Notes & Known Limitations

- Use a production WSGI server (e.g. Gunicorn on Linux or Waitress on Windows) instead of Flask's development server.
- Configure a persistent rate-limit backend (such as Redis) via `RATELIMIT_STORAGE_URI` instead of `memory://` for multi-worker deployments.
- Payment processing and rider tracking are honest local simulations intended for development and demonstration.
- Live deployment to a cloud host has **not** been executed; only local development has been verified.
