from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import admin_user, current_user
from ..models import Organization, User
from ..schemas import (
    LoginIn, MeOut, OrgOut, OrgUpdate, PasswordChange, RegisterIn, SignupStatus, UserCreate, UserOut,
)
from ..security import (
    SESSION_COOKIE, burn_password_check, create_token, hash_password, ip_login_limiter, login_limiter,
    register_limiter, verify_password,
)
from ..seed import seed_document_types
from ..services import org_out

router = APIRouter(prefix="/api", tags=["conta"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "-"


def _start_session(response: Response, user: User) -> MeOut:
    """Grava o token num cookie httpOnly: o JavaScript da página não consegue lê-lo (proteção contra XSS)."""
    response.set_cookie(
        SESSION_COOKIE,
        create_token(user.id, user.token_version),
        max_age=settings.token_hours * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        path="/",
    )
    return MeOut(user=UserOut.model_validate(user), org=org_out(user.org))


def _email_taken(db: Session, email: str) -> bool:
    return db.scalar(select(func.count()).select_from(User).where(User.email == email.lower())) > 0


def signup_open(db: Session) -> bool:
    return settings.open_signup or db.scalar(select(func.count()).select_from(Organization)) == 0


@router.get("/auth/signup", response_model=SignupStatus)
def signup_status(db: Session = Depends(get_db)):
    return SignupStatus(open=signup_open(db))


@router.post("/auth/register", response_model=MeOut, status_code=201)
def register(data: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    """Cria uma empresa nova e o seu primeiro administrador."""
    if not signup_open(db):
        raise HTTPException(403, "O cadastro de novas empresas está fechado. Peça a um administrador para criar seu acesso.")
    ip = _client_ip(request)
    if register_limiter.blocked(ip):
        raise HTTPException(429, "Muitos cadastros a partir desta rede. Tente de novo mais tarde.")
    register_limiter.hit(ip)
    if _email_taken(db, data.email):
        raise HTTPException(409, "Já existe uma conta com este e-mail.")
    org = Organization(name=data.org_name.strip(), alert_emails=data.email.lower())
    db.add(org)
    db.flush()
    user = User(
        org_id=org.id,
        name=data.name.strip(),
        email=data.email.lower(),
        password_hash=hash_password(data.password),
        role="admin",
    )
    db.add(user)
    seed_document_types(db, org.id)
    db.commit()
    db.refresh(user)
    return _start_session(response, user)


@router.post("/auth/login", response_model=MeOut)
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    ip = _client_ip(request)
    key = f"{email}|{ip}"
    if login_limiter.blocked(key) or ip_login_limiter.blocked(ip):
        raise HTTPException(429, "Muitas tentativas. Aguarde 15 minutos e tente de novo.")
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        burn_password_check(data.password)  # mesmo tempo de resposta de uma senha errada
    if user is None or not verify_password(data.password, user.password_hash):
        login_limiter.hit(key)
        ip_login_limiter.hit(ip)
        # mesma mensagem nos dois casos: não revela se o e-mail tem conta
        raise HTTPException(401, "E-mail ou senha incorretos.")
    login_limiter.reset(key)
    return _start_session(response, user)


@router.post("/auth/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, secure=settings.cookie_secure, samesite="strict")


@router.post("/auth/logout-all", status_code=204)
def logout_everywhere(response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Invalida todas as sessões abertas deste usuário (ex.: celular perdido, PC compartilhado)."""
    user.token_version += 1
    db.commit()
    logout(response)


@router.put("/auth/password", response_model=MeOut)
def change_password(
    data: PasswordChange, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(400, "A senha atual não confere.")
    user.password_hash = hash_password(data.new_password)
    user.token_version += 1  # derruba outras sessões; esta recebe um cookie novo
    db.commit()
    return _start_session(response, user)


@router.get("/auth/me", response_model=MeOut)
def me(user: User = Depends(current_user)):
    return MeOut(user=UserOut.model_validate(user), org=org_out(user.org))


# ---------- organização ----------
@router.get("/org", response_model=OrgOut)
def get_org(user: User = Depends(current_user)):
    return org_out(user.org)


@router.put("/org", response_model=OrgOut)
def update_org(data: OrgUpdate, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    org = db.get(Organization, user.org_id)
    org.name = data.name.strip()
    org.cnpj = (data.cnpj or "").strip() or None
    org.alert_emails = ",".join(e.lower() for e in data.alert_emails)
    org.alert_days = ",".join(str(d) for d in data.alert_days)
    db.commit()
    return org_out(org)


# ---------- usuários da empresa ----------
@router.get("/users", response_model=list[UserOut])
def list_users(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(User).where(User.org_id == user.org_id).order_by(User.name)).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(data: UserCreate, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    if _email_taken(db, data.email):
        raise HTTPException(409, "Já existe uma conta com este e-mail.")
    new = User(
        org_id=user.org_id,
        name=data.name.strip(),
        email=data.email.lower(),
        password_hash=hash_password(data.password),
        role=data.role,
    )
    db.add(new)
    db.commit()
    return new


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    if user_id == user.id:
        raise HTTPException(400, "Você não pode excluir a sua própria conta.")
    target = db.get(User, user_id)
    if not target or target.org_id != user.org_id:
        raise HTTPException(404, "Usuário não encontrado.")
    db.delete(target)
    db.commit()
