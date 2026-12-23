"""Configuração central (variáveis de ambiente). Nunca colocar segredos reais no código."""
from decimal import Decimal
from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_SECRET = "dev-only-insecure-secret-key-change-me-0000000000"
_DEV_WEBHOOK_SECRET = "dev-only-mock-webhook-secret"


def normalize_database_url(url: str) -> str:
    """Força o driver psycopg2 (instalado em requirements) em URLs PostgreSQL.

    Aceita os formatos que o Render/Heroku e o SQLAlchemy usam:
    postgres://, postgresql://, postgresql+psycopg://
    """
    url = url.strip()
    for prefix in ("postgres://", "postgresql://", "postgresql+psycopg://"):
        if url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix):]
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_name: str = "VERTIL PAY"
    environment: str = "development"  # development | test | staging | production
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    docs_enabled: bool = True

    # --- Base de dados / cache ---
    database_url: str = "postgresql+psycopg2://vertil:change-me@localhost:5432/vertil"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: int = 30
    redis_url: str | None = None  # sem Redis => rate limit em memória (apenas 1 processo)

    # --- Segurança ---
    secret_key: str = _DEV_SECRET
    data_encryption_keys: str | None = None  # chaves Fernet separadas por vírgula (a 1.ª cifra)
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 14
    jwt_issuer: str = "vertil-pay"
    jwt_audience: str = "vertil-pay-api"
    max_failed_logins: int = 5
    lockout_minutes: int = 15
    email_verification_ttl_hours: int = 24
    password_reset_ttl_minutes: int = 30
    trust_proxy_headers: bool = False
    allowed_hosts: list[str] = ["*"]
    cors_origins: list[str] = []

    # --- Limites de pedidos ---
    rate_limit_enabled: bool = True
    rate_limit_default_requests: int = 120
    rate_limit_default_window_seconds: int = 60
    rate_limit_auth_requests: int = 10
    rate_limit_auth_window_seconds: int = 60
    max_request_body_bytes: int = 1_048_576
    max_upload_bytes: int = 5_242_880

    # --- Identidade ---
    identity_storage_dir: str = "./data/identity"
    identity_retention_days: int = 90
    identity_validity_days: int = 730
    identity_min_image_side: int = 400
    identity_provider: str = "mock"
    identity_consent_version: str = "2026-01"

    # --- Financeiro (moeda interna única: USDC) ---
    supported_currencies: list[str] = ["USDC"]
    default_currency: str = "USDC"
    deposit_min: Decimal = Decimal("5.00")
    deposit_max: Decimal = Decimal("10000.00")
    deposit_expiry_hours: int = 24
    withdrawal_min: Decimal = Decimal("5.00")
    withdrawal_max: Decimal = Decimal("10000.00")
    withdrawal_daily_limit: Decimal = Decimal("20000.00")
    withdrawal_approval_threshold: Decimal = Decimal("5000.00")
    payment_min: Decimal = Decimal("0.50")
    payment_max: Decimal = Decimal("10000.00")

    # --- P2P (parceiros/agentes) ---
    p2p_require_identity: bool = True
    p2p_min_order_usdc: Decimal = Decimal("5.00")
    p2p_max_order_usdc: Decimal = Decimal("10000.00")
    p2p_offer_ttl_minutes: int = 15            # tempo para algum parceiro aceitar
    p2p_pay_deadline_minutes: int = 30         # tempo para pagar depois de aceite
    p2p_partner_min_balance_usdc: Decimal = Decimal("500.00")  # saldo inicial exigido para ser/estar ativo
    p2p_partner_daily_limit_usdc: Decimal = Decimal("20000.00")
    p2p_partner_online_window_minutes: int = 10  # sem sinal de vida => deixa de receber pedidos
    p2p_fee_bps: int = 100                     # taxa da operação (100 = 1%), cobrada sobre o USDC
    p2p_partner_share_pct: int = 50            # % da taxa que vai para o parceiro (comissão)

    # --- Registo / onboarding ---
    google_client_id: str | None = None          # ID de cliente OAuth do Google (público; só em variável de ambiente)
    blocked_countries: list[str] = ["CU", "IR", "KP", "SY"]  # países sem acesso (alargue por variável de ambiente)
    terms_version: str = "2026-01"
    phone_verification_mode: str = "demo"        # demo | off  (fornecedor SMS/WhatsApp real: a integrar)
    phone_demo_code: str = "123456"              # código aceite no modo demo (nunca em produção)
    p2p_require_phone: bool = True               # exige telefone verificado antes do primeiro depósito
    p2p_min_age: int = 18

    # --- Administrador inicial e modo de teste (tudo por variáveis de ambiente) ---
    admin_email: str | None = None               # cria o admin no arranque se ainda não existir
    admin_password: str | None = None            # só para a criação inicial; remova a variável depois
    admin_name: str = "Administrador"
    admin_country: str = "AO"
    admin_reset_password: bool = False           # true = repõe a palavra-passe do admin (desligue a seguir)
    test_features_enabled: bool = False          # liga o crédito de teste (NUNCA em produção)
    test_credit_max_usdc: Decimal = Decimal("1000.00")       # máximo por crédito
    test_credit_user_cap_usdc: Decimal = Decimal("5000.00")  # máximo acumulado por utilizador
    maintenance_interval_seconds: int = 30       # prazos e congelamentos automáticos (sem worker)
    support_email: str | None = None
    support_whatsapp: str | None = None          # só dígitos com indicativo, ex.: 244923456789

    # --- P2P: segurança ---
    p2p_require_proof: bool = True               # "Já paguei" exige comprovativo
    p2p_confirm_deadline_minutes: int = 30       # tempo para o receptor confirmar; depois congela o parceiro
    p2p_proof_max_bytes: int = 950_000           # abaixo do limite de corpo dos pedidos (MAX_REQUEST_BODY_BYTES)
    p2p_chat_max_chars: int = 1000
    p2p_chat_rate_per_minute: int = 20

    # --- Fornecedores de pagamento ---
    payment_provider: str = "mock"
    allow_mock_providers: bool = True
    mock_webhook_secret: str = _DEV_WEBHOOK_SECRET
    webhook_tolerance_seconds: int = 300
    provider_timeout_seconds: float = 10.0
    provider_max_retries: int = 2

    # --- Antifraude ---
    fraud_velocity_window_minutes: int = 10
    fraud_velocity_max_ops: int = 5
    fraud_large_amount: dict[str, Decimal] = {"USDC": Decimal("1000")}
    fraud_review_threshold: int = 40
    fraud_hold_threshold: int = 80
    fraud_new_account_hours: int = 24

    # --- Notificações ---
    email_backend: str = "console"  # console | memory | resend
    email_from: str = "no-reply@vertil.example"
    email_api_key: str | None = None  # chave da API do fornecedor de email (só em variável de ambiente)

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_database_url(cls, v):
        return normalize_database_url(v) if isinstance(v, str) else v

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @model_validator(mode="after")
    def _validate_production(self):
        if self.environment in {"production", "staging"}:
            problems = []
            if self.secret_key == _DEV_SECRET or len(self.secret_key) < 32:
                problems.append("SECRET_KEY inseguro")
            if not self.data_encryption_keys:
                problems.append("DATA_ENCRYPTION_KEYS em falta")
            if self.debug:
                problems.append("DEBUG não pode estar ativo")
            if self.allow_mock_providers or self.payment_provider == "mock" or self.identity_provider == "mock":
                problems.append("fornecedores MOCK não são permitidos")
            if self.mock_webhook_secret == _DEV_WEBHOOK_SECRET and self.allow_mock_providers:
                problems.append("segredo de webhook por defeito")
            if "*" in self.allowed_hosts:
                problems.append("ALLOWED_HOSTS não pode ser '*'")
            if self.email_backend == "console":
                problems.append("EMAIL_BACKEND=console não é permitido")
            if self.email_backend == "resend" and not self.email_api_key:
                problems.append("EMAIL_API_KEY em falta para EMAIL_BACKEND=resend")
            if self.test_features_enabled:
                problems.append("TEST_FEATURES_ENABLED não é permitido")
            if self.p2p_require_phone and self.phone_verification_mode == "demo":
                problems.append("PHONE_VERIFICATION_MODE=demo não é permitido")
            if problems:
                raise ValueError("Configuração inválida para " + self.environment + ": " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
