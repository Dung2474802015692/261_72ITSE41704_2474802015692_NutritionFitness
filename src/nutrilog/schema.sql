-- NutriLog schema. Dates are ISO text (YYYY-MM-DD) in the user's local date.
-- Created with IF NOT EXISTS so the application can apply it on every start.

CREATE TABLE IF NOT EXISTS app_user (
    id            INTEGER PRIMARY KEY,
    username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'member' CHECK (role IN ('member', 'admin')),
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS profile (
    user_id        INTEGER PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE,
    sex            TEXT    NOT NULL CHECK (sex IN ('male', 'female')),
    age            INTEGER NOT NULL CHECK (age BETWEEN 13 AND 120),
    height_cm      REAL    NOT NULL CHECK (height_cm BETWEEN 100 AND 250),
    weight_kg      REAL    NOT NULL CHECK (weight_kg BETWEEN 30 AND 300),
    activity_level TEXT    NOT NULL CHECK (activity_level IN ('sedentary', 'light', 'moderate', 'hard'))
);

CREATE TABLE IF NOT EXISTS goal (
    user_id           INTEGER PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE,
    goal_type         TEXT    NOT NULL CHECK (goal_type IN ('lose', 'maintain', 'gain')),
    weekly_rate_kg    REAL    NOT NULL CHECK (weekly_rate_kg BETWEEN 0 AND 2),
    target_weight_kg  REAL    NOT NULL CHECK (target_weight_kg BETWEEN 30 AND 300),
    daily_target_kcal INTEGER NOT NULL CHECK (daily_target_kcal > 0)
);

CREATE TABLE IF NOT EXISTS food_item (
    id            INTEGER PRIMARY KEY,
    name          TEXT    NOT NULL UNIQUE,
    kcal_per_100g REAL    NOT NULL CHECK (kcal_per_100g BETWEEN 0 AND 900),
    protein_g     REAL    NOT NULL CHECK (protein_g >= 0),
    carbs_g       REAL    NOT NULL CHECK (carbs_g >= 0),
    fat_g         REAL    NOT NULL CHECK (fat_g >= 0),
    is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    CHECK (protein_g + carbs_g + fat_g <= 100)
);

CREATE TABLE IF NOT EXISTS recipe (
    id       INTEGER PRIMARY KEY,
    user_id  INTEGER NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    name     TEXT    NOT NULL,
    servings INTEGER NOT NULL CHECK (servings BETWEEN 1 AND 50),
    UNIQUE (user_id, name)
);

CREATE TABLE IF NOT EXISTS recipe_ingredient (
    recipe_id INTEGER NOT NULL REFERENCES recipe(id) ON DELETE CASCADE,
    food_id   INTEGER NOT NULL REFERENCES food_item(id),
    grams     REAL    NOT NULL CHECK (grams BETWEEN 1 AND 2000),
    PRIMARY KEY (recipe_id, food_id)
);

-- Nutrient values are copied into the entry, so later food edits or
-- deactivation never change what a Member already logged.
CREATE TABLE IF NOT EXISTS meal_entry (
    id         INTEGER PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    entry_date TEXT    NOT NULL CHECK (entry_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    meal_type  TEXT    NOT NULL CHECK (meal_type IN ('breakfast', 'lunch', 'dinner', 'snack')),
    food_id    INTEGER REFERENCES food_item(id),
    recipe_id  INTEGER REFERENCES recipe(id) ON DELETE SET NULL,
    label      TEXT    NOT NULL,
    grams      REAL    NOT NULL CHECK (grams > 0),
    kcal       INTEGER NOT NULL CHECK (kcal >= 0),
    protein_g  REAL    NOT NULL CHECK (protein_g >= 0),
    carbs_g    REAL    NOT NULL CHECK (carbs_g >= 0),
    fat_g      REAL    NOT NULL CHECK (fat_g >= 0)
);
CREATE INDEX IF NOT EXISTS idx_meal_user_date ON meal_entry (user_id, entry_date);

CREATE TABLE IF NOT EXISTS exercise_type (
    id   INTEGER PRIMARY KEY,
    name TEXT    NOT NULL UNIQUE,
    met  REAL    NOT NULL CHECK (met > 0)
);

CREATE TABLE IF NOT EXISTS workout_entry (
    id               INTEGER PRIMARY KEY,
    user_id          INTEGER NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    entry_date       TEXT    NOT NULL CHECK (entry_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    exercise_type_id INTEGER NOT NULL REFERENCES exercise_type(id),
    minutes          INTEGER NOT NULL CHECK (minutes BETWEEN 1 AND 600),
    kcal_burned      INTEGER NOT NULL CHECK (kcal_burned >= 0)
);
CREATE INDEX IF NOT EXISTS idx_workout_user_date ON workout_entry (user_id, entry_date);

CREATE TABLE IF NOT EXISTS weight_measurement (
    id          INTEGER PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    measured_on TEXT    NOT NULL CHECK (measured_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    weight_kg   REAL    NOT NULL CHECK (weight_kg BETWEEN 30 AND 300),
    UNIQUE (user_id, measured_on)
);
