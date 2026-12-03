"""Integration tests through the Flask test client: accounts, validation, ownership, recipes."""
from datetime import date

from nutrilog.db import get_db

TODAY = date.today().isoformat()


def _first_meal_id(app, username):
    with app.app_context():
        return get_db().execute("SELECT m.id FROM meal_entry m JOIN app_user u ON u.id = m.user_id "
                                "WHERE u.username = ? ORDER BY m.id LIMIT 1", (username,)).fetchone()[0]


def _log_rice(browser, grams="150"):
    return browser.post("/meals", {"food_id": "1", "grams": grams, "entry_date": TODAY, "meal_type": "lunch"})


# ---------------------------------------------------------------- UC-01 accounts

def test_register_login_logout(browser):
    browser.get("/register")
    resp = browser.post("/register", {"username": "lan_nguyen", "password": "abcd1234", "confirm": "abcd1234"})
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/profile")
    browser.get("/")
    assert browser.post("/logout").status_code == 302
    assert browser.get("/").status_code == 302          # FR-02: login is required again
    assert browser.login("lan_nguyen", "abcd1234").status_code == 302


def test_tc07_password_of_seven_characters_is_refused(browser):
    browser.get("/register")
    resp = browser.post("/register", {"username": "short_pw", "password": "abc1234", "confirm": "abc1234"})
    assert resp.status_code == 400
    assert "Password must have at least 8 characters" in resp.get_data(as_text=True)


def test_duplicate_username_is_refused_ignoring_case(browser):
    browser.get("/register")
    resp = browser.post("/register", {"username": "ALICE", "password": "abcd1234", "confirm": "abcd1234"})
    assert resp.status_code == 400 and "already taken" in resp.get_data(as_text=True)


def test_wrong_password_message_does_not_say_which_part(browser):
    resp = browser.login("alice", "wrong-password")
    assert resp.status_code == 401
    assert "Invalid username or password" in resp.get_data(as_text=True)


def test_passwords_are_stored_hashed(app):
    with app.app_context():
        stored = get_db().execute("SELECT password_hash FROM app_user WHERE username = 'alice'").fetchone()[0]
    assert "Secret@123" not in stored and stored.startswith(("scrypt:", "pbkdf2:"))


def test_post_without_csrf_token_is_rejected(app, browser):
    browser.login("alice")
    resp = app.test_client().post("/login", data={"username": "alice", "password": "Secret@123"})
    assert resp.status_code == 400


def test_member_cannot_open_admin_pages(browser):
    browser.login("alice")
    assert browser.get("/admin/foods").status_code == 403


def test_login_does_not_redirect_to_another_site(browser):
    browser.get("/login")
    resp = browser.client.post("/login?next=//evil.example", data={"username": "alice", "password": "Secret@123",
                                                                    "csrf_token": browser.token})
    assert resp.headers["Location"] == "/"


# ---------------------------------------------------------------- UC-02 profile and goal

def test_profile_and_goal_saved_with_target(browser):
    browser.login("alice")
    resp = browser.post("/profile", {"sex": "male", "age": "30", "height_cm": "175", "weight_kg": "70",
                                     "activity_level": "moderate", "goal_type": "lose", "weekly_rate_kg": "0.5",
                                     "target_weight_kg": "65"}, follow_redirects=True)
    assert "daily energy target is 2,006 kcal" in resp.get_data(as_text=True)


def test_refused_goal_saves_nothing(app, browser):
    browser.login("alice")
    resp = browser.post("/profile", {"sex": "male", "age": "30", "height_cm": "175", "weight_kg": "90",
                                     "activity_level": "light", "goal_type": "lose", "weekly_rate_kg": "1.5",
                                     "target_weight_kg": "80"})
    assert resp.status_code == 400 and "BR-03a" in resp.get_data(as_text=True)
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM profile").fetchone()[0] == 0


# ---------------------------------------------------------------- UC-03 meals

def test_meal_logged_with_br01_values(browser):
    browser.login("alice")
    resp = _log_rice(browser, "150")
    assert resp.status_code == 302
    page = browser.get(f"/?d={TODAY}").get_data(as_text=True)
    assert "Cơm trắng (white rice, cooked)" in page and ">195<" in page     # 130 x 1.5


def test_tc04_zero_grams_refused(app, browser):
    browser.login("alice")
    resp = _log_rice(browser, "0")
    page = browser.get(resp.headers["Location"]).get_data(as_text=True)
    assert "Amount must be between 1 and 2000 g" in page
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM meal_entry").fetchone()[0] == 0


def test_search_ignores_case_and_vietnamese_diacritics_case(browser):
    browser.login("alice")
    page = browser.get("/meals/new?q=CƠM").get_data(as_text=True)    # NFR-08: upper-case Vietnamese
    assert "Cơm trắng" in page and "Ức gà" not in page
    assert "Ức gà" in browser.get("/meals/new?q=ức").get_data(as_text=True)


def test_deactivated_food_is_hidden_and_old_entry_kept(app, browser):
    browser.login("alice")
    _log_rice(browser)
    admin = type(browser)(app.test_client())
    admin.login("admin")
    admin.post("/admin/foods/1/toggle")
    browser.get(f"/?d={TODAY}")                            # consume the "Logged ..." flash message
    assert "No food matches" in browser.get("/meals/new?q=cơm").get_data(as_text=True)
    assert "Cơm trắng" in browser.get(f"/?d={TODAY}").get_data(as_text=True)
    assert _log_rice(browser).status_code == 302          # refused with a message, not a server error
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM meal_entry").fetchone()[0] == 1


def test_edit_meal_rescales_values(app, browser):
    browser.login("alice")
    _log_rice(browser, "100")
    entry_id = _first_meal_id(app, "alice")
    browser.get(f"/meals/{entry_id}/edit")
    browser.post(f"/meals/{entry_id}/edit", {"entry_date": TODAY, "meal_type": "dinner", "grams": "200"})
    with app.app_context():
        row = get_db().execute("SELECT grams, kcal, meal_type FROM meal_entry WHERE id = ?", (entry_id,)).fetchone()
    assert tuple(row) == (200, 260, "dinner")


# ---------------------------------------------------------------- FR-13 / NFR-03 ownership (three negative tests)

def test_tc11_member_cannot_view_another_members_entry(app, browser, other_browser):
    browser.login("alice")
    _log_rice(browser)
    entry_id = _first_meal_id(app, "alice")
    other_browser.login("bob")
    assert other_browser.get(f"/meals/{entry_id}/edit").status_code == 404


def test_member_cannot_edit_another_members_entry(app, browser, other_browser):
    browser.login("alice")
    _log_rice(browser, "100")
    entry_id = _first_meal_id(app, "alice")
    other_browser.login("bob")
    resp = other_browser.post(f"/meals/{entry_id}/edit", {"entry_date": TODAY, "meal_type": "snack", "grams": "999"})
    assert resp.status_code == 404
    with app.app_context():
        assert get_db().execute("SELECT grams FROM meal_entry WHERE id = ?", (entry_id,)).fetchone()[0] == 100


def test_member_cannot_delete_another_members_entry_or_recipe(app, browser, other_browser):
    browser.login("alice")
    _log_rice(browser)
    browser.get("/recipes/new")
    browser.post("/recipes/new", {"name": "Cơm gà", "servings": "2", "food_0": "1", "grams_0": "300"})
    entry_id = _first_meal_id(app, "alice")
    other_browser.login("bob")
    assert other_browser.post(f"/meals/{entry_id}/delete").status_code == 404
    assert other_browser.get("/recipes/1").status_code == 404
    assert other_browser.post("/recipes/1/delete").status_code == 404
    with app.app_context():
        conn = get_db()
        assert conn.execute("SELECT COUNT(*) FROM meal_entry").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM recipe").fetchone()[0] == 1


# ---------------------------------------------------------------- UC-04 workouts, UC-05 weight

def test_workout_needs_a_weight_then_uses_it(browser):
    browser.login("alice")
    data = {"entry_date": TODAY, "exercise_type_id": "1", "minutes": "30"}
    assert browser.post("/workouts", data).headers["Location"].endswith("/profile")
    browser.post("/progress/weight", {"measured_on": TODAY, "weight_kg": "70"})
    page = browser.post("/workouts", data, follow_redirects=True).get_data(as_text=True)
    assert "about 343 kcal" in page


def test_weight_out_of_range_refused(browser):
    browser.login("alice")
    page = browser.post("/progress/weight", {"measured_on": TODAY, "weight_kg": "25"},
                        follow_redirects=True).get_data(as_text=True)
    assert "Weight must be between 30 and 300 kg" in page


# ---------------------------------------------------------------- UC-06 recipes

def test_recipe_built_and_logged(app, browser):
    browser.login("alice")
    browser.get("/recipes/new")
    resp = browser.post("/recipes/new", {"name": "Cơm gà", "servings": "2", "food_0": "1", "grams_0": "300",
                                         "food_1": "2", "grams_1": "200"})
    assert resp.status_code == 302                     # (390 + 330) / 2 = 360 kcal per serving
    browser.get(resp.headers["Location"])
    browser.post("/recipes/1/log", {"entry_date": TODAY, "meal_type": "dinner"})
    with app.app_context():
        row = get_db().execute("SELECT label, grams, kcal FROM meal_entry").fetchone()
    assert tuple(row) == ("Cơm gà (1 serving)", 250, 360)


def test_recipe_with_bad_ingredient_writes_nothing(app, browser):
    browser.login("alice")
    browser.get("/recipes/new")
    resp = browser.post("/recipes/new", {"name": "Broken", "servings": "2", "food_0": "1", "grams_0": "300",
                                         "food_1": "999", "grams_1": "100"})
    assert resp.status_code == 400
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM recipe").fetchone()[0] == 0


# ---------------------------------------------------------------- UC-07 food database

def test_admin_adds_food_and_validation_names_field(browser):
    browser.login("admin")
    browser.get("/admin/foods/new")
    resp = browser.post("/admin/foods/new", {"name": "Mỡ heo", "kcal": "950", "protein": "0", "carbs": "0", "fat": "100"})
    assert resp.status_code == 400 and "Energy must be between 0 and 900" in resp.get_data(as_text=True)
    resp = browser.post("/admin/foods/new", {"name": "Phở bò", "kcal": "90", "protein": "6", "carbs": "11", "fat": "2.5"})
    assert resp.status_code == 302
    assert "Phở bò" in browser.get("/admin/foods").get_data(as_text=True)


def test_invalid_inputs_never_cause_server_error(browser):
    """NFR-05: garbage in every field gives a message, never a 500."""
    browser.login("alice")
    junk = {"entry_date": "31/02/2026", "meal_type": "brunch", "grams": "lots", "food_id": "x",
            "exercise_type_id": "x", "minutes": "x", "measured_on": "x", "weight_kg": "x",
            "sex": "x", "age": "x", "height_cm": "x", "weight": "x", "activity_level": "x", "goal_type": "x",
            "name": "", "servings": "x"}
    for url in ("/meals", "/workouts", "/progress/weight", "/profile", "/recipes/new", "/meals/new?d=bad", "/?d=bad"):
        resp = browser.post(url, junk) if "?" not in url else browser.get(url)
        assert resp.status_code < 500, url
