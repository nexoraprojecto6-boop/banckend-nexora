from fastapi import APIRouter, Depends

from app.api.v1.account.router import router as account
from app.api.v1.admin.router import router as admin
from app.api.v1.auth.router import router as auth
from app.api.v1.deposits.router import router as deposits
from app.api.v1.health import router as health
from app.api.v1.identity.router import router as identity
from app.api.v1.onboarding.router import router as onboarding
from app.api.v1.p2p.extra import router as p2p_safety
from app.api.v1.p2p.router import router as p2p
from app.api.v1.payments.router import router as payments
from app.api.v1.transactions.router import router as transactions
from app.api.v1.users.router import router as users
from app.api.v1.wallets.router import router as wallets
from app.api.v1.webhooks.router import router as webhooks
from app.api.v1.withdrawals.router import router as withdrawals
from app.bootstrap import bootstrap_once

api_router = APIRouter()
# bootstrap_once: cria o admin inicial e aplica prazos/congelamentos (ver app/bootstrap.py)
for r in (health, auth, users, identity, wallets, deposits, withdrawals, payments, transactions, webhooks, admin, p2p,
          p2p_safety, onboarding, account):
    api_router.include_router(r, dependencies=[Depends(bootstrap_once)])
