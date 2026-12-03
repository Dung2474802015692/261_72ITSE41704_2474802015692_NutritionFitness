"""Member pages: UC-02 to UC-06. Views parse input, call services and repositories, and render."""
from __future__ import annotations

from datetime import date, timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .auth import login_required
from .db import get_db
from .domain import (ACTIVITY_LEVELS, MEAL_TYPES, MealEntry, Recipe, RecipeIngredient, ValidationError,
                     WeightMeasurement, WorkoutEntry)
from .repositories import (ExerciseTypeRepository, FoodRepository, MealRepository, ProfileRepository,
                           RecipeRepository, WeightRepository, WorkoutRepository)
from .services import (GoalService, NutritionService, ProgressService, WorkoutService, parse_choice,
                       parse_date, parse_number)

bp = Blueprint("views", __name__)
RECIPE_ROWS = 8


def _day(raw=None) -> date:
    """The date from the form or query string; today if missing."""
    raw = raw if raw is not None else request.values.get("d")
    return parse_date(raw) if raw else date.today()


def _logged_days(user_id: int, end: date, days: int = 400) -> set[date]:
    return set(MealRepository(get_db()).daily_kcal(user_id, end - timedelta(days=days), end))


# ---------------------------------------------------------------- UC-05 dashboard (FR-09, FR-11)

@bp.route("/")
@login_required
def dashboard():
    try:
        day = _day()
    except ValidationError as e:
        flash(e.message, "error")
        day = date.today()
    conn, uid = get_db(), g.user.id
    goal = ProfileRepository(conn).goal(uid)
    meals = MealRepository(conn).for_day(uid, day)
    workouts = WorkoutRepository(conn).for_day(uid, day)
    summary = ProgressService.daily_summary(meals, goal.daily_target_kcal if goal else None,
                                            sum(w.kcal_burned for w in workouts))
    logged = _logged_days(uid, day)
    return render_template(
        "dashboard.html", day=day, prev_day=day - timedelta(days=1), next_day=day + timedelta(days=1),
        meals=meals, workouts=workouts, summary=summary, goal=goal, meal_types=MEAL_TYPES,
        streak=ProgressService.streak(logged, day),
        adherence=ProgressService.adherence(logged, day - timedelta(days=29), day))


# ---------------------------------------------------------------- UC-02 profile and goal (FR-03, FR-04)

@bp.route("/profile", methods=("GET", "POST"))
@login_required
def profile():
    repo = ProfileRepository(get_db())
    prof, goal = repo.get(g.user.id), repo.goal(g.user.id)
    form = request.form if request.method == "POST" else {
        "sex": prof.sex if prof else "", "age": prof.age if prof else "",
        "height_cm": prof.height_cm if prof else "", "weight_kg": prof.weight_kg if prof else "",
        "activity_level": prof.activity_level if prof else "sedentary",
        "goal_type": goal.goal_type if goal else "maintain",
        "weekly_rate_kg": goal.weekly_rate_kg if goal and goal.weekly_rate_kg else "0.5",
        "target_weight_kg": goal.target_weight_kg if goal else ""}
    breakdown = GoalService.breakdown(prof, goal.goal_type, goal.weekly_rate_kg) if prof and goal else None
    error_field = None
    if request.method == "POST":
        try:
            new_prof = GoalService.validate_profile(g.user.id, form.get("sex"), form.get("age"),
                                                    form.get("height_cm"), form.get("weight_kg"),
                                                    form.get("activity_level"))
            new_goal = GoalService.plan_goal(new_prof, form.get("goal_type"), form.get("weekly_rate_kg"),
                                             form.get("target_weight_kg"))
        except ValidationError as e:
            flash(e.message, "error")
            error_field = e.field
        else:
            repo.save_with_goal(new_prof, new_goal)
            flash(f"Saved. Your daily energy target is {new_goal.daily_target_kcal:,} kcal.", "success")
            return redirect(url_for("views.profile"))
    return render_template("profile.html", form=form, breakdown=breakdown, goal=goal,
                           activity_levels=ACTIVITY_LEVELS, error_field=error_field), (400 if error_field else 200)


# ---------------------------------------------------------------- UC-03 meals (FR-06, FR-07, FR-13)

@bp.get("/meals/new")
@login_required
def meal_new():
    q = request.args.get("q", "").strip()
    try:
        day = _day()
    except ValidationError:
        day = date.today()
    meal_type = request.args.get("meal_type") if request.args.get("meal_type") in MEAL_TYPES else "breakfast"
    foods = FoodRepository(get_db()).search(q) if q else []
    return render_template("meals/new.html", q=q, foods=foods, day=day, meal_type=meal_type,
                           meal_types=MEAL_TYPES)


@bp.post("/meals")
@login_required
def meal_create():
    f = request.form
    back = url_for("views.meal_new", q=f.get("q", ""), d=f.get("entry_date", ""), meal_type=f.get("meal_type"))
    try:
        day = parse_date(f.get("entry_date"))
        meal_type = parse_choice(f.get("meal_type"), "Meal type", MEAL_TYPES)
        grams = NutritionService.parse_grams(f.get("grams"))
        food = FoodRepository(get_db()).get(parse_number(f.get("food_id"), "Food", 1, 10**9, integer=True))
        if food is None or not food.is_active:
            raise ValidationError("Food", "Choose a food from the search results.")
        nutrients = NutritionService.for_portion(food, grams)
    except ValidationError as e:
        flash(e.message, "error")
        return redirect(back)
    MealRepository(get_db()).add(MealEntry(None, g.user.id, day, meal_type, food.name, grams, nutrients, food.id))
    flash(f"Logged {grams:g} g of {food.name}: {int(nutrients.kcal)} kcal.", "success")
    return redirect(url_for("views.dashboard", d=day.isoformat()))


def _own_meal(entry_id: int) -> MealEntry:
    entry = MealRepository(get_db()).get(entry_id, g.user.id)
    if entry is None:
        abort(404)   # also for another Member's entry, so its existence is not revealed
    return entry


@bp.route("/meals/<int:entry_id>/edit", methods=("GET", "POST"))
@login_required
def meal_edit(entry_id):
    entry = _own_meal(entry_id)
    if request.method == "POST":
        f = request.form
        try:
            day = parse_date(f.get("entry_date"))
            meal_type = parse_choice(f.get("meal_type"), "Meal type", MEAL_TYPES)
            grams = NutritionService.parse_grams(f.get("grams"))
        except ValidationError as e:
            flash(e.message, "error")
            return render_template("meals/edit.html", entry=entry, meal_types=MEAL_TYPES), 400
        # Scale the values stored in the entry, so later food changes never alter it.
        nutrients = entry.nutrients.scaled(grams / entry.grams).rounded()
        entry.entry_date, entry.meal_type, entry.grams, entry.nutrients = day, meal_type, grams, nutrients
        MealRepository(get_db()).update(entry)
        flash("Entry updated.", "success")
        return redirect(url_for("views.dashboard", d=day.isoformat()))
    return render_template("meals/edit.html", entry=entry, meal_types=MEAL_TYPES)


@bp.post("/meals/<int:entry_id>/delete")
@login_required
def meal_delete(entry_id):
    entry = _own_meal(entry_id)
    MealRepository(get_db()).delete(entry.id, g.user.id)
    flash(f"Deleted {entry.label}.", "success")
    return redirect(url_for("views.dashboard", d=entry.entry_date.isoformat()))


# ---------------------------------------------------------------- UC-04 workouts (FR-08)

@bp.route("/workouts", methods=("GET", "POST"))
@login_required
def workouts():
    conn, uid = get_db(), g.user.id
    types = ExerciseTypeRepository(conn).list()
    if request.method == "POST":
        f = request.form
        try:
            day = parse_date(f.get("entry_date"))
            ex = ExerciseTypeRepository(conn).get(parse_number(f.get("exercise_type_id"), "Exercise", 1, 10**9,
                                                               integer=True))
            if ex is None:
                raise ValidationError("Exercise", "Choose an exercise from the list.")
            minutes = WorkoutService.parse_minutes(f.get("minutes"))
        except ValidationError as e:
            flash(e.message, "error")
            return redirect(url_for("views.workouts"))
        prof = ProfileRepository(conn).get(uid)
        weight = WeightRepository(conn).latest_on_or_before(uid, day) or (prof.weight_kg if prof else None)
        if weight is None:
            flash("Set your profile first, so the energy spent can use your body weight.", "error")
            return redirect(url_for("views.profile"))
        kcal = WorkoutService.estimate_kcal(ex.met, weight, minutes)
        WorkoutRepository(conn).add(WorkoutEntry(None, uid, day, ex.id, minutes, kcal))
        flash(f"Logged {minutes} min of {ex.name}: about {kcal} kcal.", "success")
        return redirect(url_for("views.dashboard", d=day.isoformat()))
    return render_template("workouts.html", types=types, recent=WorkoutRepository(conn).recent(uid),
                           today=date.today())


@bp.post("/workouts/<int:entry_id>/delete")
@login_required
def workout_delete(entry_id):
    if not WorkoutRepository(get_db()).delete(entry_id, g.user.id):
        abort(404)
    flash("Workout deleted.", "success")
    d = request.form.get("d")
    return redirect(url_for("views.dashboard", d=d) if d else url_for("views.workouts"))


# ---------------------------------------------------------------- UC-05 weight and progress (FR-10, FR-11, FR-14)

@bp.get("/progress")
@login_required
def progress():
    conn, uid = get_db(), g.user.id
    try:
        end = _day()
    except ValidationError:
        end = date.today()
    start = end - timedelta(days=29)
    kcal = MealRepository(conn).daily_kcal(uid, start, end)
    weights = WeightRepository(conn).between(uid, start, end)
    goal = ProfileRepository(conn).goal(uid)
    logged = _logged_days(uid, end)
    days = [start + timedelta(days=i) for i in range(30)]
    return render_template(
        "progress.html", end=end, days=days, kcal=kcal, weights=weights, goal=goal,
        intake_chart=_bar_chart([kcal.get(d) for d in days], goal.daily_target_kcal if goal else None),
        weight_chart=_line_chart([(days.index(d), w) for d, w in weights]),
        streak=ProgressService.streak(logged, end),
        adherence=ProgressService.adherence(logged, start, end),
        weekly=ProgressService.weekly_summary(kcal, weights, end), today=date.today())


@bp.post("/progress/weight")
@login_required
def weight_record():
    try:
        day = parse_date(request.form.get("measured_on"))
        kg = parse_number(request.form.get("weight_kg"), "Weight", 30, 300, unit=" kg")
    except ValidationError as e:
        flash(e.message, "error")
        return redirect(url_for("views.progress"))
    WeightRepository(get_db()).record(WeightMeasurement(None, g.user.id, day, kg))
    flash(f"Recorded {kg:g} kg for {day:%d/%m/%Y}.", "success")
    return redirect(url_for("views.progress"))


W, H, PAD = 600, 180, 24   # chart size in SVG units


def _bar_chart(values: list[int | None], target: int | None) -> dict:
    top = max([v or 0 for v in values] + [target or 0, 1]) * 1.1
    step = W / len(values)
    bars = [{"x": i * step + 2, "w": step - 4, "h": (v / top) * (H - PAD), "y": H - (v / top) * (H - PAD), "v": v}
            for i, v in enumerate(values) if v]
    return {"bars": bars, "target_y": H - (target / top) * (H - PAD) if target else None, "top": int(top)}


def _line_chart(points: list[tuple[int, float]]) -> dict:
    if not points:
        return {"points": "", "dots": [], "low": None, "high": None}
    low, high = min(w for _, w in points) - 1, max(w for _, w in points) + 1
    step = W / 30
    xy = [(i * step + step / 2, H - PAD / 2 - (w - low) / (high - low) * (H - PAD), w) for i, w in points]
    return {"points": " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in xy), "dots": xy, "low": low, "high": high}


# ---------------------------------------------------------------- UC-06 recipes (FR-12)

@bp.get("/recipes")
@login_required
def recipes():
    items = RecipeRepository(get_db()).list_for_user(g.user.id)
    return render_template("recipes/list.html",
                           recipes=[(r, NutritionService.per_serving(r)) for r in items])


@bp.route("/recipes/new", methods=("GET", "POST"))
@login_required
def recipe_new():
    conn = get_db()
    foods = FoodRepository(conn).list(active_only=True)
    if request.method == "POST":
        f = request.form
        try:
            name = f.get("name", "").strip()
            servings = parse_number(f.get("servings"), "Servings", 1, 50, integer=True)
            recipe = Recipe(None, g.user.id, name, servings)
            for i in range(RECIPE_ROWS):
                food_id = f.get(f"food_{i}", "")
                if not food_id:
                    continue
                food = FoodRepository(conn).get(parse_number(food_id, "Ingredient", 1, 10**9, integer=True))
                if food is None or not food.is_active:
                    raise ValidationError("Ingredient", "An ingredient was not found in the food database.")
                grams = parse_number(f.get(f"grams_{i}"), f"Amount of {food.name}", 1, 2000, unit=" g")
                recipe.ingredients.append(RecipeIngredient(food, grams))
            NutritionService.validate_recipe(recipe)
            if RecipeRepository(conn).name_taken(g.user.id, name):
                raise ValidationError("Recipe name", "You already have a recipe with this name.")
        except ValidationError as e:
            flash(e.message, "error")
            return render_template("recipes/new.html", foods=foods, form=f, rows=RECIPE_ROWS), 400
        recipe_id = RecipeRepository(conn).add(recipe)
        flash(f"Recipe saved: {NutritionService.per_serving(recipe).kcal} kcal per serving.", "success")
        return redirect(url_for("views.recipe_detail", recipe_id=recipe_id))
    return render_template("recipes/new.html", foods=foods, form={}, rows=RECIPE_ROWS)


def _own_recipe(recipe_id: int) -> Recipe:
    recipe = RecipeRepository(get_db()).get(recipe_id, g.user.id)
    if recipe is None:
        abort(404)
    return recipe


@bp.get("/recipes/<int:recipe_id>")
@login_required
def recipe_detail(recipe_id):
    recipe = _own_recipe(recipe_id)
    return render_template("recipes/detail.html", recipe=recipe,
                           total=NutritionService.recipe_total(recipe).rounded(),
                           per_serving=NutritionService.per_serving(recipe),
                           meal_types=MEAL_TYPES, today=date.today())


@bp.post("/recipes/<int:recipe_id>/log")
@login_required
def recipe_log(recipe_id):
    recipe = _own_recipe(recipe_id)
    try:
        day = parse_date(request.form.get("entry_date"))
        meal_type = parse_choice(request.form.get("meal_type"), "Meal type", MEAL_TYPES)
    except ValidationError as e:
        flash(e.message, "error")
        return redirect(url_for("views.recipe_detail", recipe_id=recipe_id))
    per_serving = NutritionService.per_serving(recipe)
    grams = round(recipe.total_grams / recipe.servings, 1)
    MealRepository(get_db()).add(MealEntry(None, g.user.id, day, meal_type, f"{recipe.name} (1 serving)", grams,
                                           per_serving, None, recipe.id))
    flash(f"Logged one serving of {recipe.name}: {int(per_serving.kcal)} kcal.", "success")
    return redirect(url_for("views.dashboard", d=day.isoformat()))


@bp.post("/recipes/<int:recipe_id>/delete")
@login_required
def recipe_delete(recipe_id):
    recipe = _own_recipe(recipe_id)
    RecipeRepository(get_db()).delete(recipe.id, g.user.id)
    flash(f"Recipe {recipe.name} deleted. Meals already logged from it are kept.", "success")
    return redirect(url_for("views.recipes"))
