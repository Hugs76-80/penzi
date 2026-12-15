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


def test_the_page_has_the_sign_up_and_sign_in_screens():
    html = client.get("/").text
    for element_id in ("details-form", "code-form", "email-field", "switch-mode", "logout"):
        assert f'id="{element_id}"' in html
    assert "Change number" not in html


def test_the_script_no_longer_sends_a_phone_number_to_the_chat():
    script = client.get("/js/app.js").text
    assert "phone=" not in script
    assert "from:" not in script
    assert "/api/auth/me" in script
