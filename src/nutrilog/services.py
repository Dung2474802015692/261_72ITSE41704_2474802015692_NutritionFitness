"""Business layer: input validation and the business rules BR-01 to BR-04.

Services contain no SQL and no HTML (NFR-07). Rule methods work on domain
objects only, so they can be unit-tested without a database or a web page.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import date, timedelta

from werkzeug.security import check_password_hash, generate_password_hash

from .domain import (ACTIVITY_LEVELS, GOAL_TYPES, SEXES, FoodItem, Goal, MealEntry,
                     Nutrients, Profile, Recipe, User, ValidationError, round_half_up)

USERNAME_RE = re.compile(r"[A-Za-z0-9_]{3,30}")
MIN_PASSWORD_LENGTH = 8


# ---------------------------------------------------------------- input parsing

def parse_number(raw, field: str, low: float, high: float, *, integer: bool = False,
                 unit: str = "") -> float | int:
    """Parse a form value and check its range; the error names the field and the rule."""
    text = (raw or "").strip() if isinstance(raw, str) else raw
    try:
        value = int(text) if integer else float(text)
    except (TypeError, ValueError):
        kind = "a whole number" if integer else "a number"
        raise ValidationError(field, f"{field} must be {kind}.") from None
    if not math.isfinite(value) or not low <= value <= high:
        raise ValidationError(field, f"{field} must be between {low:g} and {high:g}{unit}.")
    return value


def parse_choice(raw, field: str, choices) -> str:
    if raw not in choices:
        raise ValidationError(field, f"{field} must be one of: {', '.join(choices)}.")
    return raw


def parse_date(raw, field: str = "Date") -> date:
    try:
        return date.fromisoformat((raw or "").strip())
    except ValueError:
        raise ValidationError(field, f"{field} must be a valid date (YYYY-MM-DD).") from None


# ---------------------------------------------------------------- accounts (FR-01)

class AccountService:
    def __init__(self, users):
        self.users = users

    def register(self, username: str, password: str, confirm: str, role: str = "member") -> User:
        """Web registration always creates a Member; only the CLI passes role='admin' (FR-02)."""
        username = (username or "").strip()
        if not USERNAME_RE.fullmatch(username):
            raise ValidationError("Username", "Username must be 3 to 30 letters, digits or underscores.")
        if len(password or "") < MIN_PASSWORD_LENGTH:
            raise ValidationError("Password", f"Password must have at least {MIN_PASSWORD_LENGTH} characters.")
        if password != confirm:
            raise ValidationError("Confirm password", "The two passwords do not match.")
        if self.users.by_username(username):
            raise ValidationError("Username", "This username is already taken.")
        user = User(None, username, generate_password_hash(password), role)
        user.id = self.users.add(user)
        return user

    def authenticate(self, username: str, password: str) -> User | None:
        """Return the user, or None without saying whether the name or the password was wrong."""
        user = self.users.by_username((username or "").strip())
        if user and check_password_hash(user.password_hash, password or ""):
            return user
        return None


# ---------------------------------------------------------------- BR-01 nutrition

class NutritionService:
    MIN_GRAMS, MAX_GRAMS = 1, 2000

    @staticmethod
    def validate_food(name, kcal, protein, carbs, fat, food_id=None) -> FoodItem:
        """FR-05: energy 0-900 kcal; macronutrients non-negative and at most 100 g in total."""
        name = (name or "").strip()
        if not 2 <= len(name) <= 100:
            raise ValidationError("Name", "Name must be 2 to 100 characters.")
        kcal = parse_number(kcal, "Energy", 0, 900, unit=" kcal per 100 g")
        protein = parse_number(protein, "Protein", 0, 100, unit=" g")
        carbs = parse_number(carbs, "Carbohydrate", 0, 100, unit=" g")
        fat = parse_number(fat, "Fat", 0, 100, unit=" g")
        if protein + carbs + fat > 100:
            raise ValidationError("Protein", "Protein, carbohydrate and fat together must not exceed 100 g per 100 g.")
        return FoodItem(food_id, name, Nutrients(kcal, protein, carbs, fat))

    @classmethod
    def parse_grams(cls, raw) -> float:
        return parse_number(raw, "Amount", cls.MIN_GRAMS, cls.MAX_GRAMS, unit=" g")

    @classmethod
    def for_portion(cls, food: FoodItem, grams: float) -> Nutrients:
        """Values per 100 g x grams / 100, rounded. Zero or negative amounts are refused."""
        if not cls.MIN_GRAMS <= grams <= cls.MAX_GRAMS:
            raise ValidationError("Amount", f"Amount must be between {cls.MIN_GRAMS} and {cls.MAX_GRAMS:,} g.")
        return food.per_100g.scaled(grams / 100).rounded()

    @staticmethod
    def recipe_total(recipe: Recipe) -> Nutrients:
        total = Nutrients()
        for item in recipe.ingredients:
            total = total + item.food.per_100g.scaled(item.grams / 100)
        return total

    @classmethod
    def per_serving(cls, recipe: Recipe) -> Nutrients:
        """Sum of the ingredients divided by the servings, rounded once at the end."""
        if recipe.servings < 1:
            raise ValidationError("Servings", "Servings must be at least 1.")
        return cls.recipe_total(recipe).scaled(1 / recipe.servings).rounded()

    @classmethod
    def validate_recipe(cls, recipe: Recipe) -> None:
        if not 2 <= len(recipe.name.strip()) <= 100:
            raise ValidationError("Recipe name", "Recipe name must be 2 to 100 characters.")
        if not 1 <= recipe.servings <= 50:
            raise ValidationError("Servings", "Servings must be between 1 and 50.")
        if not recipe.ingredients:
            raise ValidationError("Ingredients", "Add at least one ingredient.")
        ids = [i.food.id for i in recipe.ingredients]
        if len(ids) != len(set(ids)):
            raise ValidationError("Ingredients", "Each food may appear only once in a recipe.")


# ---------------------------------------------------------------- BR-02 / BR-03 goals

@dataclass
class TargetBreakdown:
    bmr: int
    tdee: int
    adjustment: int
    target: int


class GoalService:
    ACTIVITY_FACTORS = {"sedentary": 1.2, "light": 1.375, "moderate": 1.55, "hard": 1.725}
    KCAL_PER_KG_PER_WEEK = 1100      # about 7,700 kcal per kg spread over 7 days
    MAX_LOSS_PER_WEEK = 1.0
    MIN_TARGET = {"female": 1200, "male": 1500}
    MIN_BMI = 18.5

    @staticmethod
    def validate_profile(user_id, sex, age, height_cm, weight_kg, activity_level) -> Profile:
        """FR-03: each value must be in range; the error names the field."""
        return Profile(
            user_id=user_id,
            sex=parse_choice(sex, "Sex", SEXES),
            age=parse_number(age, "Age", 13, 120, integer=True, unit=" years"),
            height_cm=parse_number(height_cm, "Height", 100, 250, unit=" cm"),
            weight_kg=parse_number(weight_kg, "Weight", 30, 300, unit=" kg"),
            activity_level=parse_choice(activity_level, "Activity level", tuple(ACTIVITY_LEVELS)),
        )

    @staticmethod
    def bmr(p: Profile) -> float:
        """Mifflin-St Jeor: 10w + 6.25h - 5a + 5 (men) or - 161 (women)."""
        base = 10 * p.weight_kg + 6.25 * p.height_cm - 5 * p.age
        return base + (5 if p.sex == "male" else -161)

    @classmethod
    def tdee(cls, p: Profile) -> float:
        return cls.bmr(p) * cls.ACTIVITY_FACTORS[p.activity_level]

    @classmethod
    def breakdown(cls, p: Profile, goal_type: str, weekly_rate: float) -> TargetBreakdown:
        sign = {"lose": -1, "maintain": 0, "gain": 1}[goal_type]
        adjustment = sign * weekly_rate * cls.KCAL_PER_KG_PER_WEEK
        tdee = cls.tdee(p)
        return TargetBreakdown(int(round_half_up(cls.bmr(p))), int(round_half_up(tdee)),
                               int(round_half_up(adjustment)), int(round_half_up(tdee + adjustment)))

    @classmethod
    def plan_goal(cls, p: Profile, goal_type, weekly_rate, target_weight) -> Goal:
        """Validate the goal, compute the daily target (BR-02) and refuse implausible goals (BR-03)."""
        goal_type = parse_choice(goal_type, "Goal", GOAL_TYPES)
        if goal_type == "maintain":
            weekly_rate, target_weight = 0.0, p.weight_kg
        else:
            weekly_rate = parse_number(weekly_rate, "Weekly rate", 0.1, 2, unit=" kg")
            target_weight = parse_number(target_weight, "Target weight", 30, 300, unit=" kg")
            if goal_type == "lose" and target_weight >= p.weight_kg:
                raise ValidationError("Target weight", "To lose weight, the target weight must be below the current weight.")
            if goal_type == "gain" and target_weight <= p.weight_kg:
                raise ValidationError("Target weight", "To gain weight, the target weight must be above the current weight.")

        if goal_type == "lose" and weekly_rate > cls.MAX_LOSS_PER_WEEK:
            raise ValidationError("Weekly rate", f"Goal refused (BR-03a): weight loss may not exceed "
                                                 f"{cls.MAX_LOSS_PER_WEEK:g} kg per week.")
        target = cls.breakdown(p, goal_type, weekly_rate).target
        minimum = cls.MIN_TARGET[p.sex]
        if target < minimum:
            raise ValidationError("Weekly rate", f"Goal refused (BR-03b): the daily target would be {target:,} kcal, "
                                                 f"below the minimum of {minimum:,} kcal. Choose a slower rate.")
        bmi = target_weight / (p.height_cm / 100) ** 2
        if bmi < cls.MIN_BMI:
            raise ValidationError("Target weight", f"Goal refused (BR-03c): the target weight gives a BMI of "
                                                   f"{bmi:.1f}, below {cls.MIN_BMI}.")
        return Goal(p.user_id, goal_type, weekly_rate, target_weight, target)


# ---------------------------------------------------------------- FR-08 workouts

class WorkoutService:
    @staticmethod
    def parse_minutes(raw) -> int:
        return parse_number(raw, "Duration", 1, 600, integer=True, unit=" minutes")

    @staticmethod
    def estimate_kcal(met: float, weight_kg: float, minutes: int) -> int:
        """Energy spent = MET x body weight (kg) x hours."""
        return int(round_half_up(met * weight_kg * minutes / 60))


# ---------------------------------------------------------------- BR-04 progress

@dataclass
class DailySummary:
    totals: Nutrients
    target: int | None
    burned: int

    @property
    def remaining(self) -> int | None:
        # The activity factor already covers planned exercise, so workouts are shown but not added back.
        return None if self.target is None else self.target - int(self.totals.kcal)


@dataclass
class WeeklySummary:
    start: date
    end: date
    logged_days: int
    average_kcal: int | None
    weight_change: float | None


class ProgressService:
    @staticmethod
    def daily_summary(entries: list[MealEntry], target: int | None, burned: int = 0) -> DailySummary:
        totals = Nutrients()
        for e in entries:
            totals = totals + e.nutrients
        return DailySummary(totals.rounded(), target, burned)

    @staticmethod
    def streak(logged_days: set[date], day: date) -> int:
        """Consecutive logged days ending on `day`; zero if `day` itself is not logged."""
        count = 0
        while day - timedelta(days=count) in logged_days:
            count += 1
        return count

    @staticmethod
    def adherence(logged_days: set[date], start: date, end: date) -> float:
        """Logged days in [start, end] divided by the number of days in the period."""
        if end < start:
            raise ValueError("end must not be before start")
        days = (end - start).days + 1
        return sum(1 for d in logged_days if start <= d <= end) / days

    @staticmethod
    def weekly_summary(daily_kcal: dict[date, int], weights: list[tuple[date, float]], end: date) -> WeeklySummary:
        """FR-14: average energy over logged days, logged days, and weight change over 7 days."""
        start = end - timedelta(days=6)
        kcal = [v for d, v in daily_kcal.items() if start <= d <= end]
        in_week = sorted((d, w) for d, w in weights if start <= d <= end)
        change = round_half_up(in_week[-1][1] - in_week[0][1], 1) if len(in_week) >= 2 else None
        avg = int(round_half_up(sum(kcal) / len(kcal))) if kcal else None
        return WeeklySummary(start, end, len(kcal), avg, change)
