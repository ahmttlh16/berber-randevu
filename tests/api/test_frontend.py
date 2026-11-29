"""Web arayüzü dosyalarının doğru sunulduğunu dener, veritabanı kullanmaz."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.routers.frontend import STATIC_DIR
from app.main import app

SCRIPTS = sorted(STATIC_DIR.rglob("*.js"))


@pytest.fixture
def web() -> TestClient:
    # Bağlam yöneticisi kullanılmaz: lifespan çalışmaz, veritabanına bağlanılmaz.
    return TestClient(app)


def test_home_page_is_served_with_security_headers(web: TestClient) -> None:
    response = web.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    assert response.headers["cache-control"] == "no-cache"
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert '<html lang="tr">' in response.text


def test_home_page_files_exist(web: TestClient) -> None:
    paths = re.findall(r'(?:href|src)="(/[^"]+)"', web.get("/").text)
    assert len(paths) == 4
    for path in paths:
        assert web.get(path).status_code == 200, path


def test_fonts_in_stylesheet_are_served(web: TestClient) -> None:
    fonts = re.findall(r'url\("([^"]+)"\)', web.get("/static/styles.css").text)
    assert len(fonts) == 2
    for font in fonts:
        response = web.get(font)
        assert response.status_code == 200, font
        assert response.headers["content-type"] == "font/woff2"
        assert response.content.startswith(b"wOF2")


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda path: path.name)
def test_scripts_are_served_as_javascript(web: TestClient, script: Path) -> None:
    # Tür yanlışsa tarayıcı modülü çalıştırmaz (Windows'ta sık görülür).
    response = web.get(f"/static/{script.relative_to(STATIC_DIR).as_posix()}")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/javascript")
    assert response.headers["cache-control"] == "no-cache"

    for imported in re.findall(r'from "(\.[^"]+)"', response.text):
        assert (script.parent / imported).resolve().is_file(), imported


def test_missing_and_outside_files_are_not_served(web: TestClient) -> None:
    for path in ("/static/yok.js", "/static/%2e%2e/main.py", "/static/..%5cmain.py"):
        response = web.get(path)
        assert response.status_code == 404, path
        assert response.json() == {"detail": "Adres bulunamadı"}


def test_frontend_is_not_in_api_docs() -> None:
    paths = app.openapi()["paths"]
    assert "/" not in paths
    assert not any(path.startswith("/static") for path in paths)
