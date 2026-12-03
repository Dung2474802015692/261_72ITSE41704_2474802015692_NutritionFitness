# Test log

## Automated tests

Run with `.venv\Scripts\python -m pytest -v`. Result on 03/12/2026 (Windows 11, Python 3.12.10): **52 passed**.

| File | What it covers |
|---|---|
| `tests/test_rules.py` | BR-01 to BR-04, FR-05, FR-08 and FR-14 on domain objects only (no database, no web page) |
| `tests/test_web.py` | UC-01 to UC-07 through the Flask test client: validation messages, ownership (NFR-03), CSRF, transactions |

Each planned test case from the proposal has an automated test:

| Planned case | Automated test |
|---|---|
| TC-01 BMR, man | `test_tc01_bmr_man` |
| TC-02 loss 1.5 kg/week refused | `test_tc02_refuses_loss_above_one_kg_per_week` |
| TC-03 150 g at 250 kcal/100 g | `test_tc03_portion_scales_per_100g` |
| TC-04 amount 0 g refused | `test_tc04_zero_grams_refused` |
| TC-05 streak 3, adherence 75% | `test_tc05_streak_and_adherence` |
| TC-06 BMR, woman | `test_tc06_bmr_woman` |
| TC-07 seven-character password refused | `test_tc07_password_of_seven_characters_is_refused` |
| TC-08 height 99 cm refused | `test_tc08_profile_refuses_height_99` |
| TC-09 food at 950 kcal refused | `test_tc09_food_refuses_950_kcal` |
| TC-10 recipe 600 kcal / 3 servings | `test_tc10_recipe_per_serving` |
| TC-11 another Member's entry gives 404 | `test_tc11_member_cannot_view_another_members_entry` |
| TC-12 target 1,100 kcal for a woman refused | `test_tc12_refuses_target_below_minimum_for_woman` |

## Defects found and fixed

| ID | Found by | Defect | Fix |
|---|---|---|---|
| D-01 | `test_post_without_csrf_token_is_rejected` | A POST from a brand-new session with no CSRF token was accepted. The session held no token, and comparing an empty string with an empty string passed. | The check now fails when the session has no token (`src/nutrilog/__init__.py`). |

## Non-functional checks

**NFR-01 performance.** Measured on 03/12/2026 with the seed data on the student's laptop. Member `minh_tran` has
730 days and 5,283 meal entries (more than 730 × 5). The figures are 20 requests per page through the Flask test
client, so they leave out network and browser rendering time.

| Page | Median | Slowest |
|---|---|---|
| Dashboard `/` | 4.8 ms | 29.2 ms |
| Progress `/progress` (30-day charts) | 5.1 ms | 17.2 ms |
| Meal search `/meals/new?q=c` | 3.1 ms | 12.9 ms |
| Workouts `/workouts` | 3.2 ms | 8.4 ms |

All pages are well under the one-second limit.

**NFR-02 usability.** Walkthrough in the browser:
1. Open *Log meal*.
2. Type "XOÀI" and press Enter.
3. Type 200 in the row for Xoài (mango).
4. Press Save.

That is four interactions. The dashboard then showed the 120 kcal entry.

**NFR-06 portability (fresh clone).** On 03/12/2026 the branch `feature/flask-core` was cloned into an empty
folder on Windows 11 with Python 3.12.10. Following the README: create the virtual environment, install
`requirements.txt`, run the tests (**52 passed**), run `flask --app src/nutrilog seed`, and start the server. The
login page answered HTTP 200. The clone was made from the local repository, because the branch had not been pushed
yet. Ubuntu was not tested.

**NFR-08 localisation.** Searching for the upper-case "XOÀI" and "CƠM" finds "Xoài (mango)" and "Cơm trắng". The search
uses Python `str.casefold` registered as an SQLite function, because SQLite's `lower()` only folds ASCII letters.
