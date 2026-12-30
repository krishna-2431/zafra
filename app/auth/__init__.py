from flask import Blueprint, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash
from app.extensions import db, limiter
from app.models import CustomerProfile, User
from app.utils.formatting import clean_text, safe_next_url, validate_email, validate_phone

bp = Blueprint("auth", __name__)


@bp.route("/register", methods=["GET", "POST"])
@limiter.limit("20 per minute", methods=["POST"])
def register_page():
    next_url = safe_next_url(request.args.get("next") or request.form.get("next"), "/home")
    if current_user.is_authenticated:
        return redirect("/owner/dashboard" if current_user.is_owner else next_url)

    errors = {}
    form_data = {"name": "", "email": "", "phone": ""}

    if request.method == "POST":
        name = clean_text(request.form.get("name", ""), 120)
        email, email_err = validate_email(request.form.get("email", ""))
        raw_phone = request.form.get("phone", "")
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        form_data = {"name": name, "email": request.form.get("email", "").strip(), "phone": raw_phone.strip()}

        if len(name) < 2:
            errors["name"] = "Enter your full name (at least 2 characters)."
        if email_err:
            errors["email"] = email_err
        phone = None
        if raw_phone.strip():
            phone, phone_err = validate_phone(raw_phone)
            if phone_err:
                errors["phone"] = phone_err
        if len(password) < 8:
            errors["password"] = "Password must be at least 8 characters."
        if password != confirm:
            errors["confirm_password"] = "Passwords do not match."
        if not errors and User.query.filter_by(email=email).first():
            errors["email"] = "An account with this email already exists."

        if not errors:
            user = User(
                name=name,
                email=email,
                phone=phone,
                password_hash=generate_password_hash(password),
                role="customer",
            )
            user.profile = CustomerProfile()
            db.session.add(user)
            db.session.commit()
            login_user(user)
            return redirect(next_url)

    return render_template("auth/register.html", errors=errors, form_data=form_data, next_url=next_url)


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("12 per minute", methods=["POST"])
def login_page():
    next_url = safe_next_url(request.args.get("next") or request.form.get("next"), "/home")
    if current_user.is_authenticated:
        return redirect("/owner/dashboard" if current_user.is_owner else next_url)

    error = None
    email_val = ""
    if request.method == "POST":
        email, email_err = validate_email(request.form.get("email", ""))
        password = request.form.get("password", "")
        email_val = request.form.get("email", "").strip()
        if email_err or not password:
            error = "Enter your email and password."
        else:
            user = User.query.filter_by(email=email).first()
            if user is None or not check_password_hash(user.password_hash, password):
                error = "Email or password is incorrect."
            elif not user.is_active:
                error = "This account is deactivated."
            else:
                login_user(user, remember=bool(request.form.get("remember")))
                if user.is_owner and next_url == "/home":
                    return redirect(url_for("owner.dashboard"))
                return redirect(next_url)

    return render_template("auth/login.html", error=error, email_val=email_val, next_url=next_url)


@bp.post("/logout")
def logout_action():
    logout_user()
    return redirect(url_for("auth.login_page"))
