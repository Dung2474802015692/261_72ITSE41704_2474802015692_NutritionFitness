# NutriLog: Personal Nutrition and Fitness Logging Application

Course project for **72ITSE41704 – Application Programming Project**, Van Lang University
(class group 261_72ITSE41704_01, lecturer Dr. Nguyen Tri Hai).
Topic 14 of the course catalogue.

NutriLog is a web application for one person to log meals, recipes, workouts and body weight. It works out a
daily energy target from a profile and a goal, refuses goals that are not plausible, and shows the day's balance,
a 30-day progress chart, a streak and an adherence rate.

## Team

| Member | Student ID | Role |
|---|---|---|
| Nguyễn Dũng | 2474802015692 | Individual project: analysis, design, implementation, testing, report |

## Technology stack

| Part | Choice |
|---|---|
| Language | Python 3.12 |
| Web framework | Flask 3.1 with Jinja2 templates |
| Database | SQLite through Python's built-in `sqlite3` module |
| Passwords | Werkzeug salted hashing (scrypt) |
| Charts | Inline SVG drawn by the server (works without internet access) |
| Tests | pytest |

## Run it

You need Python 3.12 and Git.

**Windows (PowerShell)**

```powershell
git clone https://github.com/Dung2474802015692/261_72ITSE41704_2474802015692_NutritionFitness.git
cd 261_72ITSE41704_2474802015692_NutritionFitness
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\flask --app src/nutrilog seed
.venv\Scripts\flask --app src/nutrilog run
```

**Ubuntu 22.04 or later**

```bash
git clone https://github.com/Dung2474802015692/261_72ITSE41704_2474802015692_NutritionFitness.git
cd 261_72ITSE41704_2474802015692_NutritionFitness
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/flask --app src/nutrilog seed
.venv/bin/flask --app src/nutrilog run
```

Open <http://127.0.0.1:5000>. The `seed` step is needed only once. It takes a few seconds and creates the database
at `src/instance/nutrilog.sqlite`. Delete that file to start again from an empty database.

## Sample accounts

Created by `flask --app src/nutrilog seed`. All data are synthetic.

| Username | Password | Role | Synthetic profile |
|---|---|---|---|
| `admin` | `Admin@2026` | Administrator | Maintains the food database |
| `lan_nguyen` | `Demo@2026` | Member | Woman, 24, losing 0.5 kg a week |
| `minh_tran` | `Demo@2026` | Member | Man, 30, losing 0.5 kg a week |
| `an_pham` | `Demo@2026` | Member | Man, 21, gaining 0.25 kg a week |

Each Member has two years of meals, workouts and weights. These passwords are for a local demonstration only.

To create an Administrator by hand (FR-02: the only way to make one):

```powershell
.venv\Scripts\flask --app src/nutrilog create-admin your_name
```

## Configuration

Optional environment variables:

| Variable | Purpose | Default |
|---|---|---|
| `NUTRILOG_SECRET_KEY` | Signs the session cookie | A random key on each start, which logs everyone out when the app restarts |
| `NUTRILOG_DATABASE` | Path of the SQLite file | `src/instance/nutrilog.sqlite` |

Sessions end after 30 minutes without activity.

## Tests

```powershell
.venv\Scripts\python -m pytest
```

There are 52 automated tests. `tests/test_rules.py` tests business rules BR-01 to BR-04 with no database.
`tests/test_web.py` tests accounts, validation, ownership checks and recipes through the Flask test client.

## Repository layout

| Path | Contents |
|---|---|
| `src/nutrilog/domain.py` | Domain classes (User, Profile, Goal, FoodItem, Recipe, RecipeIngredient, MealEntry, ExerciseType, WorkoutEntry, WeightMeasurement) |
| `src/nutrilog/services.py` | Business layer: validation and rules BR-01 to BR-04 (no SQL, no HTML) |
| `src/nutrilog/repositories.py` | Data-access layer: all SQL |
| `src/nutrilog/schema.sql` | Database schema with keys and CHECK constraints |
| `src/nutrilog/auth.py`, `views.py`, `admin.py` | Web layer (Flask blueprints) |
| `src/nutrilog/templates/`, `static/` | Pages and stylesheet |
| `src/nutrilog/cli.py`, `seed_data.py` | `seed` and `create-admin` commands; reference foods and exercises |
| `tests/` | Automated tests |
| `docs/` | Diagrams, test log and report material |

## Data sources

Food values per 100 g are rounded from USDA FoodData Central. MET values for exercises come from the
2011 Compendium of Physical Activities (Ainsworth et al.). The energy target uses the Mifflin–St Jeor equation.
NutriLog does not give medical advice.

## Status

Version 1.0. All seven use cases are implemented:
- UC-01 accounts
- UC-02 profile and goal
- UC-03 meals
- UC-04 workouts
- UC-05 summary, weight and progress, including the weekly summary
- UC-06 recipes
- UC-07 food database

See `docs/` for what changed from the proposal.
