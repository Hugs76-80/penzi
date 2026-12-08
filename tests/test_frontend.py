from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_the_website_is_served_at_the_root():
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Penzi" in response.text


def test_api_routes_still_win_over_the_website():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "penzi"}


def test_the_stylesheet_and_script_are_served():
    assert client.get("/css/style.css").status_code == 200
    assert client.get("/js/app.js").status_code == 200
