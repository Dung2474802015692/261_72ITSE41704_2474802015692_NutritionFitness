import re

import pytest

from nutrilog import create_app
from nutrilog.db import get_db
from nutrilog.domain import User
from nutrilog.repositories import UserRepository
from werkzeug.security import generate_password_hash

PASSWORD = "Secret@123"


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.sqlite"), "SECRET_KEY": "test"})
    with app.app_context():
        conn = get_db()
        with conn:
            conn.executemany("INSERT INTO food_item (name, kcal_per_100g, protein_g, carbs_g, fat_g) VALUES (?,?,?,?,?)",
                             [("Cơm trắng (white rice, cooked)", 130, 2.7, 28.2, 0.3),
                              ("Ức gà (chicken breast, roasted)", 165, 31.0, 0.0, 3.6),
                              ("Test food 250", 250, 10, 30, 10)])
            conn.execute("INSERT INTO exercise_type (name, met) VALUES ('Running, 6 mph', 9.8)")
        users = UserRepository(conn)
        for name, role in (("alice", "member"), ("bob", "member"), ("admin", "admin")):
            users.add(User(None, name, generate_password_hash(PASSWORD), role))
    return app


class Browser:
    """A test client that reads the CSRF token from each page, like a real form submit."""

    def __init__(self, client):
        self.client = client
        self.token = None

    def get(self, url, **kw):
        resp = self.client.get(url, **kw)
        m = re.search(r'name="csrf_token" value="([^"]+)"', resp.get_data(as_text=True))
        if m:
            self.token = m.group(1)
        return resp

    def post(self, url, data=None, **kw):
        if self.token is None:
            self.get("/login")
        data = dict(data or {}, csrf_token=self.token)
        return self.client.post(url, data=data, **kw)

    def login(self, username, password=PASSWORD):
        self.get("/login")
        resp = self.post("/login", {"username": username, "password": password})
        self.get("/")   # session was reset at login, so fetch a fresh token
        return resp


@pytest.fixture
def browser(app):
    return Browser(app.test_client())


@pytest.fixture
def other_browser(app):
    return Browser(app.test_client())
