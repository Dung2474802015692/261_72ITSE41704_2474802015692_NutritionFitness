from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_home_renders():
    assert "Nutrition &amp; Fitness Log" in client.get("/").text
