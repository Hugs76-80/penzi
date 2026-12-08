import json

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def manifest():
    response = client.get("/manifest.json")
    assert response.status_code == 200
    return json.loads(response.text)


def test_the_manifest_describes_an_installable_app():
    data = manifest()
    assert data["name"] == "Penzi"
    assert data["display"] == "standalone"
    assert data["start_url"] == "/"
    assert data["theme_color"] == "#BB435C"


def test_the_manifest_has_the_icon_sizes_browsers_require():
    icons = manifest()["icons"]
    sizes = {icon["sizes"] for icon in icons}
    assert {"192x192", "512x512"} <= sizes
    assert any(icon.get("purpose") == "maskable" for icon in icons)


def test_every_icon_in_the_manifest_is_served_as_a_png():
    for icon in manifest()["icons"]:
        response = client.get(icon["src"])
        assert response.status_code == 200
        assert response.content.startswith(PNG_SIGNATURE)


def test_the_service_worker_is_served_from_the_root():
    response = client.get("/sw.js")
    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]


def test_the_page_links_the_manifest():
    assert 'rel="manifest"' in client.get("/").text
