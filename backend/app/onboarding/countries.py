"""Países (ISO 3166), moeda local e indicativo telefónico. Bloqueios vêm da configuração (BLOCKED_COUNTRIES)."""
import re

from app.onboarding.countries_data import COUNTRIES

UNSET = "ZZ"
BY_CODE = {c[0]: c for c in COUNTRIES}
_DIALS = {c[3] for c in COUNTRIES if c[3]}


def exists(code: str | None) -> bool:
    return bool(code) and code.upper() in BY_CODE


def local_currency(code: str | None) -> str:
    c = BY_CODE.get((code or "").upper())
    return c[2] if c else ""


def is_blocked(code: str, blocked: list[str]) -> bool:
    return code.upper() in {b.upper() for b in blocked}


def list_allowed(blocked: list[str]) -> list[dict]:
    return [{"code": c, "name": n, "currency": cur, "dial": d} for c, n, cur, d in COUNTRIES
            if not is_blocked(c, blocked) and cur]


def normalize_phone(raw: str, country: str) -> str:
    """Devolve o número em formato E.164 (+244...) ou levanta ValueError. Valida formato e indicativo;
    a prova de posse do número é feita pela verificação por código."""
    s = re.sub(r"[^\d+]", "", raw or "")
    if s.startswith("00"):
        s = "+" + s[2:]
    if not s.startswith("+"):
        dial = BY_CODE.get(country.upper(), ("", "", "", ""))[3]
        if not dial:
            raise ValueError("país sem indicativo")
        s = "+" + dial + s.lstrip("0")
    if not re.fullmatch(r"\+[1-9]\d{7,14}", s):
        raise ValueError("formato inválido")
    digits = s[1:]
    if not any(digits.startswith(d) for d in _DIALS if len(d) <= 3):
        raise ValueError("indicativo desconhecido")
    return s
