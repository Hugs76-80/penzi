from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.auth import router as auth_router
from app.api.inbox import router as inbox_router
from app.api.sms import router as sms_router
from app.config import settings
from app.database import get_db

app = FastAPI(title="Penzi")
app.include_router(sms_router)
app.include_router(inbox_router)
app.include_router(auth_router)

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "penzi"}


@app.get("/api/config-check")
def config_check():
    return {
        "shortcode": settings.shortcode,
        "sms_gateway": settings.sms_gateway,
        "database_url_loaded": bool(settings.database_url),
        "onfon_key_set": bool(settings.onfon_api_key),
    }


@app.get("/api/db-check")
def db_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"database": "connected"}


# The website. Must stay LAST: "/" matches every path no API route claimed.
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
