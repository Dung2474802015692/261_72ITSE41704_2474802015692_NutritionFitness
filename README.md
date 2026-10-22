# Personal Nutrition & Fitness Logging Application

Final project for two Van Lang University courses:

- **72ITSE41704 – Application Programming Project** (solo): Dung — analysis, design, implementation, testing.
- **72ITDS30103 – Software Development Platforms** (team of 2): Dung + _teammate_ — Docker, CI/CD, cloud deploy, AI feature.

Logs food and workouts, computes calories and macros from portions and recipes,
derives daily targets from BMR/activity, and builds a budget shopping list for recipes.

## Tech stack

Python 3.12 · FastAPI · Jinja2 · SQLAlchemy · PostgreSQL · pytest

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; use `source .venv/bin/activate` on macOS/Linux
pip install -r requirements.txt
uvicorn app.main:app --app-dir src --reload
```

Open http://127.0.0.1:8000.

## Test

```bash
pytest
```

## Repository layout

| Folder  | Contents                       |
|---------|--------------------------------|
| `src/`  | Application source             |
| `tests/`| Automated tests                |
| `docs/` | Diagrams, proposal, report     |

## Status

Week 1 — skeleton.
