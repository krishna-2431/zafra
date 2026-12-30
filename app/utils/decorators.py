from functools import wraps
from flask import abort, redirect, request, url_for
from flask_login import current_user
from app.utils.formatting import api_error


def login_required_json(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return api_error("Please sign in to continue.", 401, code="auth_required")
        return view_func(*args, **kwargs)

    return wrapped


def owner_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login_page", next=request.full_path.rstrip("?")))
        if current_user.role != "owner":
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped


def owner_required_json(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return api_error("Please sign in to continue.", 401, code="auth_required")
        if current_user.role != "owner":
            return api_error("Restaurant owner access required.", 403, code="forbidden")
        return view_func(*args, **kwargs)

    return wrapped


def admin_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        # Return 404 (not 403/redirect) so non-admins cannot discover admin routes.
        if not current_user.is_authenticated or current_user.role != "admin":
            abort(404)
        return view_func(*args, **kwargs)

    return wrapped
