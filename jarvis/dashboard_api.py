"""Serve fixed dashboard assets; token remains in browser memory."""
from pathlib import Path
from fastapi import APIRouter
from fastapi.responses import FileResponse

ROOT = Path(__file__).parent / "dashboard"
HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
           "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"}


def dashboard_router():
    router = APIRouter()
    @router.get("/dashboard")
    def index():
        return FileResponse(ROOT / "index.html", headers=HEADERS, media_type="text/html")
    @router.get("/dashboard/style.css")
    def style():
        return FileResponse(ROOT / "style.css", headers=HEADERS, media_type="text/css")
    @router.get("/dashboard/app.js")
    def script():
        return FileResponse(ROOT / "app.js", headers=HEADERS, media_type="text/javascript")
    return router
