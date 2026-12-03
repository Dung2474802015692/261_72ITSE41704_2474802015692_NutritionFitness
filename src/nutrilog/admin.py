"""UC-07: the Administrator maintains the food database (FR-05)."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from .auth import admin_required
from .db import get_db
from .domain import ValidationError
from .repositories import FoodRepository
from .services import NutritionService

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.get("/foods")
@admin_required
def foods():
    q = request.args.get("q", "").strip().casefold()
    items = [f for f in FoodRepository(get_db()).list() if q in f.name.casefold()]
    return render_template("admin/foods.html", foods=items, q=request.args.get("q", ""))


@bp.route("/foods/new", methods=("GET", "POST"), defaults={"food_id": None})
@bp.route("/foods/<int:food_id>/edit", methods=("GET", "POST"))
@admin_required
def food_form(food_id):
    repo = FoodRepository(get_db())
    food = repo.get(food_id) if food_id else None
    if food_id and food is None:
        abort(404)
    if request.method == "POST":
        f = request.form
        try:
            item = NutritionService.validate_food(f.get("name"), f.get("kcal"), f.get("protein"), f.get("carbs"),
                                                  f.get("fat"), food_id)
            if repo.name_taken(item.name, food_id):
                raise ValidationError("Name", "A food with this name already exists.")
        except ValidationError as e:
            flash(e.message, "error")
            return render_template("admin/food_form.html", food=food, form=f, error_field=e.field), 400
        if food_id:
            repo.update(item)
            flash(f"Updated {item.name}. Entries already logged keep their values.", "success")
        else:
            repo.add(item)
            flash(f"Added {item.name}.", "success")
        return redirect(url_for("admin.foods"))
    form = {}
    if food:
        n = food.per_100g
        form = {"name": food.name, "kcal": f"{n.kcal:g}", "protein": f"{n.protein_g:g}",
                "carbs": f"{n.carbs_g:g}", "fat": f"{n.fat_g:g}"}
    return render_template("admin/food_form.html", food=food, form=form, error_field=None)


@bp.post("/foods/<int:food_id>/toggle")
@admin_required
def food_toggle(food_id):
    repo = FoodRepository(get_db())
    food = repo.get(food_id)
    if food is None:
        abort(404)
    repo.set_active(food_id, not food.is_active)
    state = "reactivated" if not food.is_active else "deactivated; it no longer appears in search"
    flash(f"{food.name} {state}.", "success")
    return redirect(url_for("admin.foods"))
