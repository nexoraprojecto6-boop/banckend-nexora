"""Comprovativos de pagamento (imagens ou PDF pequenos), guardados na base de dados."""
import hashlib
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.exceptions import NotFoundError, UnprocessableError
from app.models.p2p import P2POrder, P2PProof
from app.models.user import User
from app.p2p.orders import P2POrderService, S

MAX_PER_USER_PER_ORDER = 5


def sniff(data: bytes) -> str | None:
    """Tipo real pelo conteúdo (não confia no cabeçalho enviado pelo cliente)."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"%PDF"):
        return "application/pdf"
    return None


class ProofService:
    def __init__(self, db: Session, settings: Settings):
        self.db, self.settings = db, settings
        self.orders = P2POrderService(db, settings)

    def add(self, user: User, order_id: uuid.UUID, filename: str, data: bytes, ip: str | None = None) -> P2PProof:
        order, _ = self.orders.party(user, order_id)
        if order.status not in (S.ASSIGNED, S.PAID, S.DISPUTED):
            raise UnprocessableError("Já não é possível enviar comprovativos nesta ordem.", code="PROOF_CLOSED")
        if not data or len(data) > self.settings.p2p_proof_max_bytes:
            raise UnprocessableError(f"Ficheiro vazio ou acima de {self.settings.p2p_proof_max_bytes // 1000} KB.",
                                     code="PROOF_SIZE")
        ctype = sniff(data)
        if ctype is None:
            raise UnprocessableError("Formato não suportado. Envie uma imagem (JPEG, PNG ou WEBP) ou PDF.",
                                     code="PROOF_FORMAT")
        n = self.db.scalar(select(func.count()).select_from(P2PProof).where(
            P2PProof.order_id == order.id, P2PProof.uploader_id == user.id)) or 0
        if n >= MAX_PER_USER_PER_ORDER:
            raise UnprocessableError("Limite de comprovativos atingido para esta ordem.", code="PROOF_LIMIT")
        p = P2PProof(order_id=order.id, uploader_id=user.id, filename=(filename or "comprovativo")[:200],
                     content_type=ctype, size=len(data), sha256=hashlib.sha256(data).hexdigest(), data=data)
        self.db.add(p)
        self.db.flush()
        record(self.db, action="p2p.proof_uploaded", actor_id=user.id, entity_type="p2p_order", entity_id=order.id,
               ip=ip, details={"sha256": p.sha256, "size": p.size})
        self.db.commit()
        return p

    def list_for(self, order_id: uuid.UUID) -> list[P2PProof]:
        return list(self.db.scalars(select(P2PProof).where(P2PProof.order_id == order_id).order_by(P2PProof.created_at)))

    def get(self, viewer: User, proof_id: uuid.UUID, is_admin: bool) -> P2PProof:
        p = self.db.get(P2PProof, proof_id)
        if p is None:
            raise NotFoundError("Comprovativo não encontrado.")
        if not is_admin:
            self.orders.party(viewer, p.order_id)  # 404 se não for parte da ordem
        return p

    @staticmethod
    def uploader_role(order: P2POrder, p: P2PProof) -> str:
        return "user" if p.uploader_id == order.user_id else "partner"
