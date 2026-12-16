from pathlib import Path

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


def _read(name: str) -> str:
    return (FRONTEND / name).read_text(encoding="utf-8")


def test_only_whatsapp_links_are_clickable_and_never_through_inner_html():
    script = _read("js/app.js")
    assert "wa\\.me" in script
    assert ".innerHTML" not in script


def test_the_connect_google_strip_exists_and_is_wired_up():
    page = _read("index.html")
    script = _read("js/app.js")
    assert 'id="connect-google"' in page
    assert 'id="connect-google-button"' in page
    assert "/api/auth/google/link" in script