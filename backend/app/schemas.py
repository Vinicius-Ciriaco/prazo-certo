from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, field_validator

Category = Literal["colaborador", "empresa"]
Role = Literal["admin", "membro"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth / organização ----------
def _check_password(v: str) -> str:
    if len(v.encode("utf-8")) > 72:
        raise ValueError("A senha pode ter no máximo 72 bytes.")
    if v.strip() != v or not v.strip():
        raise ValueError("A senha não pode começar ou terminar com espaço.")
    return v


NewPassword = Annotated[str, Field(min_length=8, max_length=72), AfterValidator(_check_password)]


class RegisterIn(BaseModel):
    org_name: str = Field(min_length=2, max_length=160)
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: NewPassword


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: NewPassword


class SignupStatus(BaseModel):
    open: bool


class LoginIn(BaseModel):
    # no login não validamos formato: só comparamos com o que está cadastrado
    email: str = Field(min_length=3, max_length=160)
    password: str = Field(max_length=128)


class OrgOut(BaseModel):
    id: int
    name: str
    cnpj: str | None
    alert_emails: list[str]
    alert_days: list[int]


class OrgUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    cnpj: str | None = Field(default=None, max_length=18)
    alert_emails: list[EmailStr] = []
    alert_days: list[int] = Field(min_length=1, max_length=6)

    @field_validator("alert_days")
    @classmethod
    def _days(cls, v: list[int]) -> list[int]:
        if any(d < 0 or d > 365 for d in v):
            raise ValueError("Os marcos de aviso devem estar entre 0 e 365 dias.")
        return sorted(set(v), reverse=True)


class UserOut(ORM):
    id: int
    name: str
    email: str
    role: Role


class MeOut(BaseModel):
    user: UserOut
    org: OrgOut


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: NewPassword
    role: Role = "membro"


# ---------- colaboradores ----------
class EmployeeIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    job_title: str | None = Field(default=None, max_length=120)
    sector: str | None = Field(default=None, max_length=120)
    email: EmailStr | None = None
    active: bool = True


class EmployeeOut(ORM):
    id: int
    name: str
    job_title: str | None
    sector: str | None
    email: str | None
    active: bool
    total_docs: int = 0
    expired_docs: int = 0
    expiring_docs: int = 0


class ImportResult(BaseModel):
    created: int
    skipped: int
    errors: list[str]


# ---------- tipos de documento ----------
class DocTypeIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category: Category
    validity_months: int | None = Field(default=None, ge=1, le=240)
    description: str | None = None


class DocTypeOut(ORM):
    id: int
    name: str
    category: Category
    validity_months: int | None
    description: str | None
    in_use: int = 0


# ---------- documentos ----------
class DocTypeRef(ORM):
    id: int
    name: str
    category: Category


class EmployeeRef(ORM):
    id: int
    name: str


class DocumentOut(BaseModel):
    id: int
    type: DocTypeRef
    employee: EmployeeRef | None
    issue_date: date | None
    expiry_date: date
    days_left: int
    status: Literal["vencido", "vencendo", "em_dia"]
    notes: str | None
    has_file: bool
    file_name: str | None
    archived: bool
    created_at: datetime


# ---------- painel ----------
class Totals(BaseModel):
    total: int
    vencido: int
    vencendo: int
    em_dia: int


class TypeBreakdown(BaseModel):
    type_id: int
    name: str
    vencido: int
    vencendo: int
    em_dia: int


class DashboardOut(BaseModel):
    today: date
    warning_days: int
    totals: Totals
    upcoming: list[DocumentOut]
    by_type: list[TypeBreakdown]
    employees_total: int
    employees_irregular: int


# ---------- alertas ----------
class AlertLogOut(BaseModel):
    id: int
    document_id: int
    document_label: str
    threshold_days: int
    days_left: int
    recipients: str
    status: str
    detail: str | None
    sent_at: datetime


class AlertRunOut(BaseModel):
    organizations: int
    documents_alerted: int
    emails: int
    mode: Literal["smtp", "simulado"]
    errors: list[str]
