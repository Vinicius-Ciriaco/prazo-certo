"""Configuração lida de variáveis de ambiente (todas opcionais)."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]  # .../prazo-certo


def _env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "sim", "yes"}


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    database_url: str
    secret_key: str
    token_hours: int = 12
    max_upload_mb: int = 10
    alert_hour: int = 7
    scheduler_enabled: bool = True
    # Cadastro de novas empresas: por padrão só é aberto enquanto não existe nenhuma (instalação nova).
    open_signup: bool = False
    # Marque como verdadeiro quando o sistema estiver atrás de HTTPS.
    cookie_secure: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_tls: bool = True
    allowed_extensions: tuple[str, ...] = field(default=(".pdf", ".png", ".jpg", ".jpeg"))

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def outbox_dir(self) -> Path:
        return self.data_dir / "outbox"

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host)


def _load_secret(data_dir: Path) -> str:
    env = os.getenv("PRAZO_SECRET_KEY")
    if env:
        return env
    path = data_dir / "secret.key"
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    key = secrets.token_urlsafe(48)
    path.write_text(key, encoding="utf-8")
    return key


def load_settings() -> Settings:
    data_dir = Path(os.getenv("PRAZO_DATA_DIR", PROJECT_DIR / "data")).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    return Settings(
        data_dir=data_dir,
        database_url=os.getenv("PRAZO_DATABASE_URL", f"sqlite:///{(data_dir / 'prazocerto.db').as_posix()}"),
        secret_key=_load_secret(data_dir),
        token_hours=int(os.getenv("PRAZO_TOKEN_HOURS", "12")),
        max_upload_mb=int(os.getenv("PRAZO_MAX_UPLOAD_MB", "10")),
        alert_hour=int(os.getenv("PRAZO_ALERT_HOUR", "7")),
        scheduler_enabled=_env_bool("PRAZO_SCHEDULER", True),
        open_signup=_env_bool("PRAZO_OPEN_SIGNUP", False),
        cookie_secure=_env_bool("PRAZO_COOKIE_SECURE", False),
        smtp_host=os.getenv("PRAZO_SMTP_HOST", ""),
        smtp_port=int(os.getenv("PRAZO_SMTP_PORT", "587")),
        smtp_user=os.getenv("PRAZO_SMTP_USER", ""),
        smtp_password=os.getenv("PRAZO_SMTP_PASSWORD", ""),
        smtp_from=os.getenv("PRAZO_SMTP_FROM", os.getenv("PRAZO_SMTP_USER", "")),
        smtp_tls=_env_bool("PRAZO_SMTP_TLS", True),
    )


settings = load_settings()
