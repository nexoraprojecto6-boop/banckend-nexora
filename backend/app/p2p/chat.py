"""Conversa por ordem P2P (texto simples, guardada para auditoria)."""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.exceptions import NotFoundError, UnprocessableError
from app.models.p2p import P2PMessage, P2POrder
from app.models.user import User
from app.p2p.orders import P2POrderService, S

WRITABLE = (S.ASSIGNED, S.PAID, S.DISPUTED)


class ChatService:
    def __init__(self, db: Session, settings: Settings):
        self.db, self.settings = db, settings
        self.orders = P2POrderService(db, settings)

    def _rows(self, order: P2POrder, after: datetime | None) -> list[P2PMessage]:
        stmt = select(P2PMessage).where(P2PMessage.order_id == order.id).order_by(P2PMessage.created_at)
        if after:
            stmt = stmt.where(P2PMessage.created_at > after)
        return list(self.db.scalars(stmt.limit(500)))

    def list_for_party(self, user: User, order_id: uuid.UUID, after: datetime | None = None):
        order, role = self.orders.party(user, order_id)
        return order, role, self._rows(order, after)

    def list_for_admin(self, order_id: uuid.UUID):
        order = self.db.get(P2POrder, order_id)
        if order is None:
            raise NotFoundError("Ordem não encontrada.")
        return order, self._rows(order, None)

    def send(self, user: User, order_id: uuid.UUID, body: str) -> P2PMessage:
        order, role = self.orders.party(user, order_id)
        if order.status not in WRITABLE:
            raise UnprocessableError("A conversa desta ordem está fechada.", code="CHAT_CLOSED")
        body = (body or "").strip()
        if not body or len(body) > self.settings.p2p_chat_max_chars:
            raise UnprocessableError(f"Mensagem vazia ou acima de {self.settings.p2p_chat_max_chars} caracteres.",
                                     code="CHAT_INVALID")
        recent = self.db.scalar(select(func.count()).select_from(P2PMessage).where(
            P2PMessage.sender_id == user.id, P2PMessage.created_at > datetime.now(timezone.utc) - timedelta(minutes=1)))
        if (recent or 0) >= self.settings.p2p_chat_rate_per_minute:
            raise UnprocessableError("Demasiadas mensagens. Aguarde um momento.", code="CHAT_RATE_LIMITED")
        m = P2PMessage(order_id=order.id, sender_id=user.id, body=body)
        self.db.add(m)
        other = self.orders._partner_user_id(order) if role == "user" else order.user_id
        self.orders._notify(other, "P2P_MESSAGE", f"Nova mensagem na ordem {order.reference}")
        self.db.commit()
        return m

    @staticmethod
    def sender_role(order: P2POrder, m: P2PMessage) -> str:
        return "user" if m.sender_id == order.user_id else "partner"
