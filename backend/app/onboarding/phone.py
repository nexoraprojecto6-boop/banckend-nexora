"""Verificação de telefone. Modo 'demo': sem SMS; aceita PHONE_DEMO_CODE (apenas fora de produção).
Para ligar um fornecedor real (SMS/WhatsApp), implemente PhoneProvider e escolha-o em get_provider()."""
import sys

from app.core.config import Settings
from app.models.user import User


class PhoneProvider:
    def send_code(self, phone: str, code: str) -> None:  # pragma: no cover - interface
        raise NotImplementedError


class DemoPhoneProvider(PhoneProvider):
    def send_code(self, phone: str, code: str) -> None:
        print(f"[DEMO-SMS] para={phone} (código fixo do modo demo; nada foi enviado)", file=sys.stderr)


def get_provider(settings: Settings) -> PhoneProvider:
    if settings.phone_verification_mode == "demo":
        return DemoPhoneProvider()
    raise ValueError(f"PHONE_VERIFICATION_MODE '{settings.phone_verification_mode}' não suportado (demo | off).")


def phone_ok(user: User, settings: Settings) -> bool:
    return settings.phone_verification_mode == "off" or user.phone_verified_at is not None
