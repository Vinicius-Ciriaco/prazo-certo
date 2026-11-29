from __future__ import annotations

import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import settings

ALGORITHM = "HS256"
SESSION_COOKIE = "prazo_session"
# Cabeçalho exigido em toda requisição que altera dados (POST/PUT/DELETE). Um site malicioso não
# consegue enviá-lo para outro domínio sem permissão de CORS, o que bloqueia ataques CSRF.
CSRF_HEADER = "X-Requested-With"
CSRF_VALUE = "PrazoCerto"
BCRYPT_MAX_BYTES = 72  # o bcrypt ignora o que passa disso; recusamos em vez de truncar


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("ascii"))
    except ValueError:
        return False


# Hash usado quando o e-mail não existe: o tempo de resposta fica igual ao de uma senha errada,
# assim não dá para descobrir quais e-mails têm conta medindo o tempo do login.
_DUMMY_HASH = hash_password("senha-inexistente-para-equalizar-tempo")


def burn_password_check(password: str) -> None:
    verify_password(password, _DUMMY_HASH)


def create_token(user_id: int, version: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "ver": version, "iat": now, "exp": now + timedelta(hours=settings.token_hours)}
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_token(token: str) -> tuple[int, int] | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})
        return int(payload["sub"]), int(payload.get("ver", 0))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None


class RateLimiter:
    """Conta eventos por chave numa janela deslizante. Em memória: suficiente para um processo único."""

    def __init__(self, max_events: int, window_seconds: int):
        self.max_events = max_events
        self.window = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str) -> deque[float]:
        q = self._events[key]
        cutoff = time.monotonic() - self.window
        while q and q[0] < cutoff:
            q.popleft()
        return q

    def blocked(self, key: str) -> bool:
        return len(self._prune(key)) >= self.max_events

    def hit(self, key: str) -> None:
        self._prune(key).append(time.monotonic())

    def reset(self, key: str) -> None:
        self._events.pop(key, None)

    def clear(self) -> None:
        self._events.clear()


# 5 senhas erradas para o mesmo e-mail (força bruta em uma conta)
login_limiter = RateLimiter(max_events=5, window_seconds=15 * 60)
# 20 senhas erradas do mesmo IP, em qualquer conta (tentar uma senha comum em vários e-mails)
ip_login_limiter = RateLimiter(max_events=20, window_seconds=15 * 60)
# 5 cadastros de empresa por IP por hora
register_limiter = RateLimiter(max_events=5, window_seconds=60 * 60)


def reset_limiters() -> None:
    for limiter in (login_limiter, ip_login_limiter, register_limiter):
        limiter.clear()
