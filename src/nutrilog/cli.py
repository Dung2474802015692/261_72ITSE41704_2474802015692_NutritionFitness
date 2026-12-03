"""Command-line scripts: `flask --app nutrilog create-admin` and `flask --app nutrilog seed`."""
import random
from datetime import date, timedelta

import click

from .db import get_db
from .domain import FoodItem, Nutrients, ValidationError
from .repositories import UserRepository
from .seed_data import EXERCISES, FOODS
from .services import AccountService, GoalService, NutritionService, WorkoutService

DEMO_PASSWORD = "Demo@2026"
ADMIN_PASSWORD = "Admin@2026"

# Synthetic Members: (username, sex, age, height, start kg, current kg, activity, goal, rate, target kg)
DEMO_MEMBERS = [
    ("lan_nguyen", "female", 24, 158, 66.0, 60.0, "light", "lose", 0.5, 55.0),
    ("minh_tran", "male", 30, 172, 84.0, 78.0, "moderate", "lose", 0.5, 72.0),
    ("an_pham", "male", 21, 170, 55.0, 58.0, "light", "gain", 0.25, 62.0),
]

# Typical meals as (food name prefix, low g, high g); one option is picked per meal.
MEALS = {
    "breakfast": [[("Bánh mì", 80, 120), ("Trứng gà", 50, 100)], [("Oats", 40, 70), ("Sữa tươi", 150, 250)],
                  [("Xôi", 150, 250)], [("Bún", 200, 300), ("Ức gà", 50, 80)]],
    "lunch": [[("Cơm trắng", 150, 250), ("Đùi gà", 80, 150), ("Rau muống", 80, 150)],
              [("Cơm trắng", 150, 250), ("Cá rô phi", 100, 150), ("Bắp cải", 80, 120)],
              [("Gạo lứt", 150, 220), ("Đậu phụ", 100, 180), ("Cà chua", 50, 100)]],
    "dinner": [[("Cơm trắng", 120, 200), ("Thịt heo", 80, 130), ("Bông cải", 80, 150)],
               [("Cơm trắng", 120, 200), ("Tôm", 80, 150), ("Dưa leo", 60, 100)],
               [("Khoai lang", 150, 250), ("Ức gà", 100, 160), ("Xà lách", 50, 80)]],
    "snack": [[("Chuối", 100, 150)], [("Táo", 120, 180)], [("Sữa chua", 100, 150)], [("Đậu phộng", 20, 40)]],
}


def init_app(app):
    app.cli.add_command(create_admin)
    app.cli.add_command(seed)


@click.command("create-admin")
@click.argument("username")
@click.password_option()
def create_admin(username, password):
    """Create an Administrator account (FR-02: the only way to make one)."""
    try:
        AccountService(UserRepository(get_db())).register(username, password, password, role="admin")
    except ValidationError as e:
        raise click.ClickException(e.message)
    click.echo(f"Administrator {username} created.")


@click.command("seed")
@click.option("--days", default=730, show_default=True, help="Days of synthetic history per Member.")
@click.option("--seed-value", default=2026, show_default=True, help="Random seed, so runs are repeatable.")
def seed(days, seed_value):
    """Load foods, exercise types, an Administrator and three Members with synthetic history."""
    conn = get_db()
    with conn:
        conn.executemany("INSERT OR IGNORE INTO food_item (name, kcal_per_100g, protein_g, carbs_g, fat_g) "
                         "VALUES (?,?,?,?,?)", FOODS)
        conn.executemany("INSERT OR IGNORE INTO exercise_type (name, met) VALUES (?, ?)", EXERCISES)
    users = UserRepository(conn)
    accounts = AccountService(users)
    if not users.by_username("admin"):
        accounts.register("admin", ADMIN_PASSWORD, ADMIN_PASSWORD, role="admin")
    rng = random.Random(seed_value)
    foods = {r["name"]: FoodItem(r["id"], r["name"], Nutrients(r["kcal_per_100g"], r["protein_g"], r["carbs_g"],
                                                                r["fat_g"]))
             for r in conn.execute("SELECT * FROM food_item")}
    exercises = conn.execute("SELECT id, met FROM exercise_type").fetchall()
    for member in DEMO_MEMBERS:
        if users.by_username(member[0]):
            click.echo(f"{member[0]} exists; skipped.")
            continue
        user = accounts.register(member[0], DEMO_PASSWORD, DEMO_PASSWORD)
        _seed_member(conn, user.id, member, days, rng, foods, exercises)
        click.echo(f"Seeded {member[0]} with {days} days of history.")
    click.echo(f"Done. Member password: {DEMO_PASSWORD}; admin password: {ADMIN_PASSWORD}.")


def _food(foods: dict, prefix: str) -> FoodItem:
    return next(f for name, f in foods.items() if name.startswith(prefix))


def _seed_member(conn, uid, member, days, rng, foods, exercises):
    _, sex, age, height, start_kg, now_kg, activity, goal_type, rate, target = member
    today = date.today()
    meals, workouts, weights = [], [], []
    weight = start_kg
    # The MEALS portions give about 1,250 kcal a day; scale them so intake sits near each Member's target.
    planned = GoalService.plan_goal(GoalService.validate_profile(uid, sex, age, height, now_kg, activity),
                                    goal_type, rate, target)
    portion = planned.daily_target_kcal / 1250
    for i in range(days):
        day = today - timedelta(days=days - 1 - i)
        weight = start_kg + (now_kg - start_kg) * i / max(days - 1, 1) + rng.uniform(-0.4, 0.4)
        if rng.random() < 0.6:
            weights.append((uid, day.isoformat(), round(weight, 1)))
        # The last week is always logged so the demo shows a streak; earlier days are logged 85% of the time.
        if i < days - 7 and rng.random() > 0.85:
            continue
        day_factor = portion * rng.uniform(0.85, 1.12)
        for meal_type, options in MEALS.items():
            if meal_type == "snack" and rng.random() < 0.4:
                continue
            for prefix, low, high in rng.choice(options):
                food = _food(foods, prefix)
                grams = max(5, round(rng.randrange(low, high + 1, 5) * day_factor / 5) * 5)
                n = NutritionService.for_portion(food, grams)
                meals.append((uid, day.isoformat(), meal_type, food.id, food.name, grams, int(n.kcal), n.protein_g,
                              n.carbs_g, n.fat_g))
        if rng.random() < 0.35:
            ex_id, met = rng.choice(exercises)
            minutes = rng.randrange(20, 65, 5)
            workouts.append((uid, day.isoformat(), ex_id, minutes, WorkoutService.estimate_kcal(met, weight, minutes)))
    profile = GoalService.validate_profile(uid, sex, age, height, round(weight, 1), activity)
    goal = GoalService.plan_goal(profile, goal_type, rate, target)
    with conn:
        conn.executemany("INSERT INTO meal_entry (user_id, entry_date, meal_type, food_id, label, grams, kcal, "
                         "protein_g, carbs_g, fat_g) VALUES (?,?,?,?,?,?,?,?,?,?)", meals)
        conn.executemany("INSERT INTO workout_entry (user_id, entry_date, exercise_type_id, minutes, kcal_burned) "
                         "VALUES (?,?,?,?,?)", workouts)
        conn.executemany("INSERT INTO weight_measurement (user_id, measured_on, weight_kg) VALUES (?,?,?)", weights)
        conn.execute("INSERT INTO profile VALUES (?,?,?,?,?,?)", (uid, profile.sex, profile.age, profile.height_cm,
                                                                  profile.weight_kg, profile.activity_level))
        conn.execute("INSERT INTO goal VALUES (?,?,?,?,?)", (uid, goal.goal_type, goal.weekly_rate_kg,
                                                             goal.target_weight_kg, goal.daily_target_kcal))
