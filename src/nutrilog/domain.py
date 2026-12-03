"""Domain model: plain classes with no SQL and no HTML."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

SEXES = ("male", "female")
ACTIVITY_LEVELS = {
    "sedentary": "Little or no exercise",
    "light": "Light (1-3 days a week)",
    "moderate": "Moderate (3-5 days a week)",
    "hard": "Hard (6-7 days a week)",
}
GOAL_TYPES = ("lose", "maintain", "gain")
MEAL_TYPES = ("breakfast", "lunch", "dinner", "snack")


class ValidationError(Exception):
    """A user input broke a rule. `field` names the input, `message` is shown to the user."""

    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field
        self.message = message


class NotFoundError(Exception):
    """The record does not exist or belongs to another user."""


def round_half_up(value: float, places: int = 0) -> float:
    # Python's round() uses banker's rounding (round(2.5) == 2); the rules say "rounded".
    q = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(q, rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Nutrients:
    kcal: float = 0.0
    protein_g: float = 0.0
    carbs_g: float = 0.0
    fat_g: float = 0.0

    def __add__(self, other: Nutrients) -> Nutrients:
        return Nutrients(self.kcal + other.kcal, self.protein_g + other.protein_g,
                         self.carbs_g + other.carbs_g, self.fat_g + other.fat_g)

    def scaled(self, factor: float) -> Nutrients:
        return Nutrients(self.kcal * factor, self.protein_g * factor,
                         self.carbs_g * factor, self.fat_g * factor)

    def rounded(self) -> Nutrients:
        """Energy to whole kcal, macronutrients to one decimal place (BR-01)."""
        return Nutrients(int(round_half_up(self.kcal)), round_half_up(self.protein_g, 1),
                         round_half_up(self.carbs_g, 1), round_half_up(self.fat_g, 1))


@dataclass
class User:
    id: int | None
    username: str
    password_hash: str
    role: str = "member"

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


@dataclass
class Profile:
    user_id: int
    sex: str
    age: int
    height_cm: float
    weight_kg: float
    activity_level: str


@dataclass
class Goal:
    user_id: int
    goal_type: str
    weekly_rate_kg: float
    target_weight_kg: float
    daily_target_kcal: int


@dataclass
class FoodItem:
    id: int | None
    name: str
    per_100g: Nutrients
    is_active: bool = True


@dataclass
class RecipeIngredient:
    food: FoodItem
    grams: float


@dataclass
class Recipe:
    id: int | None
    user_id: int
    name: str
    servings: int
    ingredients: list[RecipeIngredient] = field(default_factory=list)

    @property
    def total_grams(self) -> float:
        return sum(i.grams for i in self.ingredients)


@dataclass
class MealEntry:
    id: int | None
    user_id: int
    entry_date: date
    meal_type: str
    label: str
    grams: float
    nutrients: Nutrients
    food_id: int | None = None
    recipe_id: int | None = None


@dataclass
class ExerciseType:
    id: int | None
    name: str
    met: float


@dataclass
class WorkoutEntry:
    id: int | None
    user_id: int
    entry_date: date
    exercise_type_id: int
    minutes: int
    kcal_burned: int
    exercise_name: str = ""


@dataclass
class WeightMeasurement:
    id: int | None
    user_id: int
    measured_on: date
    weight_kg: float
