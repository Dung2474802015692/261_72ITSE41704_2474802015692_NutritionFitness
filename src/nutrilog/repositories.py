"""Data-access layer: all SQL lives here. Every query on personal data filters by user_id."""
from __future__ import annotations

import sqlite3
from datetime import date

from .domain import (ExerciseType, FoodItem, Goal, MealEntry, Nutrients, Profile, Recipe,
                     RecipeIngredient, User, WeightMeasurement, WorkoutEntry)


class _Repository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn


class UserRepository(_Repository):
    @staticmethod
    def _user(r) -> User | None:
        return r and User(r["id"], r["username"], r["password_hash"], r["role"])

    def by_username(self, username: str) -> User | None:
        return self._user(self.conn.execute("SELECT * FROM app_user WHERE username = ?", (username,)).fetchone())

    def by_id(self, user_id: int) -> User | None:
        return self._user(self.conn.execute("SELECT * FROM app_user WHERE id = ?", (user_id,)).fetchone())

    def add(self, user: User) -> int:
        with self.conn:
            cur = self.conn.execute("INSERT INTO app_user (username, password_hash, role) VALUES (?, ?, ?)",
                                    (user.username, user.password_hash, user.role))
        return cur.lastrowid


class ProfileRepository(_Repository):
    def get(self, user_id: int) -> Profile | None:
        r = self.conn.execute("SELECT * FROM profile WHERE user_id = ?", (user_id,)).fetchone()
        return r and Profile(r["user_id"], r["sex"], r["age"], r["height_cm"], r["weight_kg"], r["activity_level"])

    def save_with_goal(self, p: Profile, g: Goal) -> None:
        """Profile and goal are written in one transaction, so a refused goal never leaves half a save."""
        with self.conn:
            self.conn.execute(
                "INSERT INTO profile (user_id, sex, age, height_cm, weight_kg, activity_level) VALUES (?,?,?,?,?,?) "
                "ON CONFLICT(user_id) DO UPDATE SET sex=excluded.sex, age=excluded.age, height_cm=excluded.height_cm, "
                "weight_kg=excluded.weight_kg, activity_level=excluded.activity_level",
                (p.user_id, p.sex, p.age, p.height_cm, p.weight_kg, p.activity_level))
            self.conn.execute(
                "INSERT INTO goal (user_id, goal_type, weekly_rate_kg, target_weight_kg, daily_target_kcal) "
                "VALUES (?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET goal_type=excluded.goal_type, "
                "weekly_rate_kg=excluded.weekly_rate_kg, target_weight_kg=excluded.target_weight_kg, "
                "daily_target_kcal=excluded.daily_target_kcal",
                (g.user_id, g.goal_type, g.weekly_rate_kg, g.target_weight_kg, g.daily_target_kcal))

    def goal(self, user_id: int) -> Goal | None:
        r = self.conn.execute("SELECT * FROM goal WHERE user_id = ?", (user_id,)).fetchone()
        return r and Goal(r["user_id"], r["goal_type"], r["weekly_rate_kg"], r["target_weight_kg"],
                          r["daily_target_kcal"])


class FoodRepository(_Repository):
    @staticmethod
    def _food(r) -> FoodItem | None:
        return r and FoodItem(r["id"], r["name"], Nutrients(r["kcal_per_100g"], r["protein_g"], r["carbs_g"],
                                                            r["fat_g"]), bool(r["is_active"]))

    def get(self, food_id: int) -> FoodItem | None:
        return self._food(self.conn.execute("SELECT * FROM food_item WHERE id = ?", (food_id,)).fetchone())

    def search(self, text: str, limit: int = 30) -> list[FoodItem]:
        """FR-06: active foods whose name contains `text`, ignoring case (Unicode-aware, NFR-08)."""
        rows = self.conn.execute(
            "SELECT * FROM food_item WHERE is_active = 1 AND instr(casefold(name), casefold(?)) > 0 "
            "ORDER BY name LIMIT ?", (text.strip(), limit))
        return [self._food(r) for r in rows]

    def list(self, active_only: bool = False) -> list[FoodItem]:
        sql = "SELECT * FROM food_item" + (" WHERE is_active = 1" if active_only else "") + " ORDER BY name"
        return [self._food(r) for r in self.conn.execute(sql)]

    def name_taken(self, name: str, except_id: int | None = None) -> bool:
        r = self.conn.execute("SELECT 1 FROM food_item WHERE casefold(name) = casefold(?) AND id IS NOT ?",
                              (name, except_id)).fetchone()
        return r is not None

    def add(self, f: FoodItem) -> int:
        n = f.per_100g
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO food_item (name, kcal_per_100g, protein_g, carbs_g, fat_g, is_active) VALUES (?,?,?,?,?,?)",
                (f.name, n.kcal, n.protein_g, n.carbs_g, n.fat_g, int(f.is_active)))
        return cur.lastrowid

    def update(self, f: FoodItem) -> None:
        n = f.per_100g
        with self.conn:
            self.conn.execute("UPDATE food_item SET name=?, kcal_per_100g=?, protein_g=?, carbs_g=?, fat_g=? WHERE id=?",
                              (f.name, n.kcal, n.protein_g, n.carbs_g, n.fat_g, f.id))

    def set_active(self, food_id: int, active: bool) -> None:
        with self.conn:
            self.conn.execute("UPDATE food_item SET is_active = ? WHERE id = ?", (int(active), food_id))


class RecipeRepository(_Repository):
    def add(self, recipe: Recipe) -> int:
        """NFR-04: the recipe and its ingredients are written in one transaction."""
        with self.conn:
            cur = self.conn.execute("INSERT INTO recipe (user_id, name, servings) VALUES (?, ?, ?)",
                                    (recipe.user_id, recipe.name, recipe.servings))
            self.conn.executemany("INSERT INTO recipe_ingredient (recipe_id, food_id, grams) VALUES (?, ?, ?)",
                                  [(cur.lastrowid, i.food.id, i.grams) for i in recipe.ingredients])
        return cur.lastrowid

    def name_taken(self, user_id: int, name: str) -> bool:
        return self.conn.execute("SELECT 1 FROM recipe WHERE user_id = ? AND casefold(name) = casefold(?)",
                                 (user_id, name)).fetchone() is not None

    def get(self, recipe_id: int, user_id: int) -> Recipe | None:
        r = self.conn.execute("SELECT * FROM recipe WHERE id = ? AND user_id = ?", (recipe_id, user_id)).fetchone()
        if not r:
            return None
        recipe = Recipe(r["id"], r["user_id"], r["name"], r["servings"])
        rows = self.conn.execute(
            "SELECT f.*, ri.grams FROM recipe_ingredient ri JOIN food_item f ON f.id = ri.food_id "
            "WHERE ri.recipe_id = ? ORDER BY f.name", (recipe_id,))
        recipe.ingredients = [RecipeIngredient(FoodRepository._food(x), x["grams"]) for x in rows]
        return recipe

    def list_for_user(self, user_id: int) -> list[Recipe]:
        return [self.get(r["id"], user_id) for r in
                self.conn.execute("SELECT id FROM recipe WHERE user_id = ? ORDER BY name", (user_id,))]

    def delete(self, recipe_id: int, user_id: int) -> bool:
        with self.conn:
            cur = self.conn.execute("DELETE FROM recipe WHERE id = ? AND user_id = ?", (recipe_id, user_id))
        return cur.rowcount == 1


class MealRepository(_Repository):
    @staticmethod
    def _entry(r) -> MealEntry | None:
        return r and MealEntry(r["id"], r["user_id"], date.fromisoformat(r["entry_date"]), r["meal_type"],
                               r["label"], r["grams"], Nutrients(r["kcal"], r["protein_g"], r["carbs_g"], r["fat_g"]),
                               r["food_id"], r["recipe_id"])

    @staticmethod
    def _values(e: MealEntry) -> tuple:
        n = e.nutrients
        return (e.entry_date.isoformat(), e.meal_type, e.food_id, e.recipe_id, e.label, e.grams,
                int(n.kcal), n.protein_g, n.carbs_g, n.fat_g)

    def add(self, e: MealEntry) -> int:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO meal_entry (entry_date, meal_type, food_id, recipe_id, label, grams, kcal, protein_g, "
                "carbs_g, fat_g, user_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)", self._values(e) + (e.user_id,))
        return cur.lastrowid

    def update(self, e: MealEntry) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE meal_entry SET entry_date=?, meal_type=?, food_id=?, recipe_id=?, label=?, grams=?, kcal=?, "
                "protein_g=?, carbs_g=?, fat_g=? WHERE id=? AND user_id=?", self._values(e) + (e.id, e.user_id))

    def get(self, entry_id: int, user_id: int) -> MealEntry | None:
        return self._entry(self.conn.execute("SELECT * FROM meal_entry WHERE id = ? AND user_id = ?",
                                             (entry_id, user_id)).fetchone())

    def delete(self, entry_id: int, user_id: int) -> bool:
        with self.conn:
            cur = self.conn.execute("DELETE FROM meal_entry WHERE id = ? AND user_id = ?", (entry_id, user_id))
        return cur.rowcount == 1

    def for_day(self, user_id: int, day: date) -> list[MealEntry]:
        rows = self.conn.execute(
            "SELECT * FROM meal_entry WHERE user_id = ? AND entry_date = ? "
            "ORDER BY CASE meal_type WHEN 'breakfast' THEN 1 WHEN 'lunch' THEN 2 WHEN 'dinner' THEN 3 ELSE 4 END, id",
            (user_id, day.isoformat()))
        return [self._entry(r) for r in rows]

    def daily_kcal(self, user_id: int, start: date, end: date) -> dict[date, int]:
        """Energy per logged day in [start, end]; a day with no entries is absent."""
        rows = self.conn.execute(
            "SELECT entry_date, SUM(kcal) FROM meal_entry WHERE user_id = ? AND entry_date BETWEEN ? AND ? "
            "GROUP BY entry_date", (user_id, start.isoformat(), end.isoformat()))
        return {date.fromisoformat(d): k for d, k in rows}


class ExerciseTypeRepository(_Repository):
    def list(self) -> list[ExerciseType]:
        return [ExerciseType(r["id"], r["name"], r["met"]) for r in
                self.conn.execute("SELECT * FROM exercise_type ORDER BY name")]

    def get(self, type_id: int) -> ExerciseType | None:
        r = self.conn.execute("SELECT * FROM exercise_type WHERE id = ?", (type_id,)).fetchone()
        return r and ExerciseType(r["id"], r["name"], r["met"])


class WorkoutRepository(_Repository):
    _SELECT = ("SELECT w.*, t.name AS exercise_name FROM workout_entry w "
               "JOIN exercise_type t ON t.id = w.exercise_type_id ")

    @staticmethod
    def _entry(r) -> WorkoutEntry:
        return WorkoutEntry(r["id"], r["user_id"], date.fromisoformat(r["entry_date"]), r["exercise_type_id"],
                            r["minutes"], r["kcal_burned"], r["exercise_name"])

    def add(self, w: WorkoutEntry) -> int:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO workout_entry (user_id, entry_date, exercise_type_id, minutes, kcal_burned) "
                "VALUES (?,?,?,?,?)", (w.user_id, w.entry_date.isoformat(), w.exercise_type_id, w.minutes,
                                       w.kcal_burned))
        return cur.lastrowid

    def delete(self, entry_id: int, user_id: int) -> bool:
        with self.conn:
            cur = self.conn.execute("DELETE FROM workout_entry WHERE id = ? AND user_id = ?", (entry_id, user_id))
        return cur.rowcount == 1

    def for_day(self, user_id: int, day: date) -> list[WorkoutEntry]:
        rows = self.conn.execute(self._SELECT + "WHERE w.user_id = ? AND w.entry_date = ? ORDER BY w.id",
                                 (user_id, day.isoformat()))
        return [self._entry(r) for r in rows]

    def recent(self, user_id: int, limit: int = 20) -> list[WorkoutEntry]:
        rows = self.conn.execute(self._SELECT + "WHERE w.user_id = ? ORDER BY w.entry_date DESC, w.id DESC LIMIT ?",
                                 (user_id, limit))
        return [self._entry(r) for r in rows]


class WeightRepository(_Repository):
    def record(self, m: WeightMeasurement) -> None:
        """One measurement per day; recording again on the same day replaces it."""
        with self.conn:
            self.conn.execute(
                "INSERT INTO weight_measurement (user_id, measured_on, weight_kg) VALUES (?,?,?) "
                "ON CONFLICT(user_id, measured_on) DO UPDATE SET weight_kg = excluded.weight_kg",
                (m.user_id, m.measured_on.isoformat(), m.weight_kg))

    def latest_on_or_before(self, user_id: int, day: date) -> float | None:
        r = self.conn.execute("SELECT weight_kg FROM weight_measurement WHERE user_id = ? AND measured_on <= ? "
                              "ORDER BY measured_on DESC LIMIT 1", (user_id, day.isoformat())).fetchone()
        return r and r[0]

    def between(self, user_id: int, start: date, end: date) -> list[tuple[date, float]]:
        rows = self.conn.execute("SELECT measured_on, weight_kg FROM weight_measurement WHERE user_id = ? "
                                 "AND measured_on BETWEEN ? AND ? ORDER BY measured_on",
                                 (user_id, start.isoformat(), end.isoformat()))
        return [(date.fromisoformat(d), w) for d, w in rows]
