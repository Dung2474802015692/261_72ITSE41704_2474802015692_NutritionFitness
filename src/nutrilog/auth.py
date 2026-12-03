"""UC-01: register, log in and log out (FR-01, FR-02)."""
import functools

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for

from .db import get_db
from .domain import ValidationError
from .repositories import UserRepository
from .services import AccountService

bp = Blueprint("auth", __name__)


@bp.before_app_request
def load_user():
    user_id = session.get("user_id")
    g.user = UserRepository(get_db()).by_id(user_id) if user_id else None


def login_required(view):
    """FR-02: every page except login and registration needs a logged-in user."""
    @functools.wraps(view)
    def wrapped(**kwargs):
        if g.user is None:
            return redirect(url_for("auth.login", next=request.path))
        return view(**kwargs)
    return wrapped


def admin_required(view):
    @functools.wraps(view)
    @login_required
    def wrapped(**kwargs):
        if not g.user.is_admin:
            abort(403, "This page is for the Administrator.")
        return view(**kwargs)
    return wrapped


def _start_session(user):
    session.clear()
    session.permanent = True
    session["user_id"] = user.id


@bp.route("/register", methods=("GET", "POST"))
def register():
    if request.method == "POST":
        f = request.form
        try:
            user = AccountService(UserRepository(get_db())).register(
                f.get("username", ""), f.get("password", ""), f.get("confirm", ""))
        except ValidationError as e:
            flash(e.message, "error")
            return render_template("auth/register.html", username=f.get("username", ""), error_field=e.field), 400
        _start_session(user)
        flash("Welcome to NutriLog. Set your profile and goal to get a daily target.", "success")
        return redirect(url_for("views.profile"))
    return render_template("auth/register.html", username="")


@bp.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        user = AccountService(UserRepository(get_db())).authenticate(
            request.form.get("username", ""), request.form.get("password", ""))
        if user is None:
            flash("Invalid username or password.", "error")
            return render_template("auth/login.html", username=request.form.get("username", "")), 401
        _start_session(user)
        target = request.args.get("next", "")
        # Only follow local paths, never another site.
        if not target.startswith("/") or target[1:2] in ("/", "\\"):
            target = url_for("admin.foods") if user.is_admin else url_for("views.dashboard")
        return redirect(target)
    return render_template("auth/login.html", username="")


@bp.post("/logout")
def logout():
    session.clear()
    flash("You have logged out.", "success")
    return redirect(url_for("auth.login"))
