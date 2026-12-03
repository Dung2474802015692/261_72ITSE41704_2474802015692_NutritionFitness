"""Unit tests for BR-01 to BR-04. No database and no web page are involved (NFR-07)."""
from datetime import date, timedelta

import pytest

from nutrilog.domain import FoodItem, MealEntry, Nutrients, Profile, Recipe, RecipeIngredient, ValidationError
from nutrilog.services import GoalService, NutritionService, ProgressService, WorkoutService

FOOD_250 = FoodItem(1, "Test food", Nutrients(250, 10, 30, 10))


def profile(sex="male", age=30, height=175, weight=70, activity="sedentary"):
    return Profile(1, sex, age, height, weight, activity)


# ---------------------------------------------------------------- BR-01 nutrition from portions

def test_tc03_portion_scales_per_100g():
    n = NutritionService.for_portion(FOOD_250, 150)
    assert (n.kcal, n.protein_g, n.carbs_g, n.fat_g) == (375, 15.0, 45.0, 15.0)


def test_br01_rounds_half_up():
    food = FoodItem(2, "x", Nutrients(101, 1.25, 0, 0))
    n = NutritionService.for_portion(food, 50)        # 50.5 kcal, 0.625 g protein
    assert (n.kcal, n.protein_g) == (51, 0.6)
    n = NutritionService.for_portion(FoodItem(3, "y", Nutrients(0, 2.5, 0, 0)), 3)  # 0.075 -> 0.1
    assert n.protein_g == 0.1


@pytest.mark.parametrize("grams", [0, -5, 2000.5])
def test_br01_refuses_amount_out_of_range(grams):
    with pytest.raises(ValidationError) as e:
        NutritionService.for_portion(FOOD_250, grams)
    assert e.value.field == "Amount"


def test_tc10_recipe_per_serving():
    rice = FoodItem(1, "rice", Nutrients(130, 2.7, 28.2, 0.3))
    chicken = FoodItem(2, "chicken", Nutrients(165, 31, 0, 3.6))
    # 300 g rice = 390 kcal, 127.27 g chicken = 210 kcal -> 600 kcal, 3 servings -> 200 kcal
    recipe = Recipe(None, 1, "Rice and chicken", 3,
                    [RecipeIngredient(rice, 300), RecipeIngredient(chicken, 127.2727)])
    assert NutritionService.per_serving(recipe).kcal == 200


def test_br01_recipe_rejects_zero_servings_and_duplicates():
    recipe = Recipe(None, 1, "Bad", 0, [RecipeIngredient(FOOD_250, 100)])
    with pytest.raises(ValidationError):
        NutritionService.per_serving(recipe)
    dup = Recipe(None, 1, "Dup", 1, [RecipeIngredient(FOOD_250, 100), RecipeIngredient(FOOD_250, 50)])
    with pytest.raises(ValidationError, match="only once"):
        NutritionService.validate_recipe(dup)


# ---------------------------------------------------------------- BR-02 daily target

def test_tc01_bmr_man():
    assert GoalService.bmr(profile()) == 1648.75
    assert GoalService.breakdown(profile(), "maintain", 0).bmr == 1649


def test_tc06_bmr_woman():
    assert GoalService.bmr(profile("female", 25, 165, 60)) == 1345.25


def test_br02_target_uses_activity_factor_and_rate():
    p = profile(activity="moderate")                   # 1648.75 x 1.55 = 2555.5625
    b = GoalService.breakdown(p, "lose", 0.5)          # - 550
    assert (b.tdee, b.adjustment, b.target) == (2556, -550, 2006)
    assert GoalService.breakdown(p, "gain", 0.25).target == 2831   # + 275


# ---------------------------------------------------------------- BR-03 plausible goals

def test_tc02_refuses_loss_above_one_kg_per_week():
    with pytest.raises(ValidationError, match="BR-03a"):
        GoalService.plan_goal(profile(weight=90), "lose", "1.5", "80")


def test_br03_accepts_exactly_one_kg_per_week():
    goal = GoalService.plan_goal(profile(weight=90, activity="moderate"), "lose", "1.0", "80")
    assert goal.daily_target_kcal > 1500


def test_tc12_refuses_target_below_minimum_for_woman():
    p = profile("female", 25, 150, 50)                 # BMR 1151.5, TDEE 1381.8, -550 -> 832
    with pytest.raises(ValidationError, match="BR-03b"):
        GoalService.plan_goal(p, "lose", "0.5", "47")


def test_br03_refuses_target_bmi_below_18_5():
    p = profile(height=180, weight=65, activity="hard")
    with pytest.raises(ValidationError, match="BR-03c"):
        GoalService.plan_goal(p, "lose", "0.25", "58")  # 58 / 1.8^2 = 17.9


def test_br03_maintain_ignores_rate_and_target():
    goal = GoalService.plan_goal(profile(), "maintain", "", "")
    assert (goal.weekly_rate_kg, goal.target_weight_kg, goal.daily_target_kcal) == (0.0, 70, 1979)


def test_tc08_profile_refuses_height_99():
    with pytest.raises(ValidationError) as e:
        GoalService.validate_profile(1, "male", "30", "99", "70", "light")
    assert e.value.field == "Height" and "100" in e.value.message


# ---------------------------------------------------------------- BR-04 streak and adherence

D1 = date(2026, 11, 1)
LOGGED = {D1, D1 + timedelta(days=1), D1 + timedelta(days=2)}


def test_tc05_streak_and_adherence():
    assert ProgressService.streak(LOGGED, D1 + timedelta(days=2)) == 3
    assert ProgressService.adherence(LOGGED, D1, D1 + timedelta(days=3)) == 0.75


def test_br04_streak_is_zero_when_day_not_logged():
    assert ProgressService.streak(LOGGED, D1 + timedelta(days=3)) == 0


def test_br04_adherence_counts_only_days_in_period():
    assert ProgressService.adherence(LOGGED, D1 + timedelta(days=1), D1 + timedelta(days=1)) == 1.0
    assert ProgressService.adherence(LOGGED, D1 + timedelta(days=10), D1 + timedelta(days=19)) == 0.0


def test_fr14_weekly_summary():
    end = D1 + timedelta(days=6)
    kcal = {D1: 1800, D1 + timedelta(days=2): 2000, D1 - timedelta(days=1): 9999}  # last one is outside the week
    weights = [(D1, 70.0), (end, 69.4)]
    s = ProgressService.weekly_summary(kcal, weights, end)
    assert (s.logged_days, s.average_kcal, s.weight_change) == (2, 1900, -0.6)


def test_fr09_daily_summary_remaining():
    entries = [MealEntry(1, 1, D1, "lunch", "a", 100, Nutrients(600, 20, 70, 15)),
               MealEntry(2, 1, D1, "dinner", "b", 100, Nutrients(500, 30, 40, 20))]
    s = ProgressService.daily_summary(entries, 2000, burned=300)
    assert (s.totals.kcal, s.remaining, s.burned) == (1100, 900, 300)


# ---------------------------------------------------------------- FR-08 workouts

def test_fr08_workout_energy():
    assert WorkoutService.estimate_kcal(9.8, 70, 30) == 343    # 9.8 x 70 x 0.5


@pytest.mark.parametrize("raw", ["0", "601", "abc", "12.5"])
def test_fr08_duration_range(raw):
    with pytest.raises(ValidationError):
        WorkoutService.parse_minutes(raw)


# ---------------------------------------------------------------- FR-05 food validation

def test_tc09_food_refuses_950_kcal():
    with pytest.raises(ValidationError) as e:
        NutritionService.validate_food("Lard", "950", "0", "0", "100")
    assert e.value.field == "Energy"


def test_fr05_food_refuses_macros_over_100g():
    with pytest.raises(ValidationError, match="100 g"):
        NutritionService.validate_food("Odd", "400", "40", "40", "30")
