from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .alerts import run_alerts
from .config import PROJECT_DIR, settings
from .db import SessionLocal, create_tables
from .routers import alerts, auth, dashboard, doc_types, documents, employees
from .security import CSRF_HEADER, CSRF_VALUE

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("prazocerto")

FRONTEND_DIST = PROJECT_DIR / "frontend" / "dist"


def _scheduled_alerts() -> None:
    with SessionLocal() as db:
        r = run_alerts(db)
        log.info("Alertas: %s documento(s), %s e-mail(s), erros=%s", r.documents_alerted, r.emails, r.errors)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    create_tables()
    scheduler = None
    if settings.scheduler_enabled:
        scheduler = BackgroundScheduler(timezone="America/Sao_Paulo")
        scheduler.add_job(_scheduled_alerts, "cron", hour=settings.alert_hour, minute=0, id="alertas_diarios")
        scheduler.add_job(_scheduled_alerts, id="alertas_inicio")  # uma vez ao iniciar
        scheduler.start()
        log.info("Rotina de alertas agendada para %02d:00 (%s).", settings.alert_hour,
                 "SMTP" if settings.smtp_configured else "modo simulação: data/outbox")
    yield
    if scheduler:
        scheduler.shutdown(wait=False)


app = FastAPI(title="PrazoCerto API", version=__version__, lifespan=lifespan)

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'"
)
# limite do corpo da requisição: anexo + folga para os campos do formulário
MAX_BODY = (settings.max_upload_mb + 1) * 1024 * 1024


@app.middleware("http")
async def security_layer(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and request.method not in SAFE_METHODS:
        # proteção CSRF: navegadores não deixam outro site enviar este cabeçalho
        if request.headers.get(CSRF_HEADER) != CSRF_VALUE:
            return JSONResponse({"detail": "Requisição bloqueada pela proteção contra CSRF."}, status_code=403)
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_BODY:
            return JSONResponse({"detail": f"Envio maior que o limite de {settings.max_upload_mb} MB."}, status_code=413)

    response = await call_next(request)
    h = response.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Referrer-Policy", "no-referrer")
    h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
    h.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    if not path.startswith(("/docs", "/redoc")):  # a página /docs usa scripts de CDN
        h.setdefault("Content-Security-Policy", CSP)
    if path.startswith("/api/"):
        h.setdefault("Cache-Control", "no-store")
    if settings.cookie_secure:
        h.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response

for r in (auth.router, employees.router, doc_types.router, documents.router, dashboard.router, alerts.router):
    app.include_router(r)


@app.get("/api/health", tags=["sistema"])
def health():
    return {
        "ok": True,
        "version": __version__,
        "email_mode": "smtp" if settings.smtp_configured else "simulado",
        "alert_hour": settings.alert_hour,
    }


# Em produção o próprio backend entrega a interface compilada (um processo só).
if FRONTEND_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404)
        candidate = (FRONTEND_DIST / path).resolve()
        if path and candidate.is_file() and FRONTEND_DIST.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
