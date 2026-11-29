"""Web arayüzünün dosyalarını sunar. Arayüz, verileri API'den alır."""

import mimetypes
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope

STATIC_DIR = Path(__file__).resolve().parents[2] / "static"

# Windows kayıt defteri .js için yanlış tür verebilir, tarayıcı da modülü çalıştırmaz.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("font/woff2", ".woff2")

# Tarayıcı dosyayı saklayabilir ama her kullanımda güncel olup olmadığını sorar.
CACHE_HEADERS = {"Cache-Control": "no-cache"}
INDEX_HEADERS = CACHE_HEADERS | {
    # Yalnızca bu sunucudaki dosyalar çalışır, sayfaya eklenen kodlar çalışmaz.
    "Content-Security-Policy": (
        "default-src 'self'; base-uri 'none'; form-action 'self'; "
        "frame-ancestors 'none'; object-src 'none'"
    ),
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


class FrontendFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        response.headers.update(CACHE_HEADERS)
        return response


router = APIRouter(include_in_schema=False)


@router.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", headers=INDEX_HEADERS)
