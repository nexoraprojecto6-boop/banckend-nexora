import { useCallback, useEffect, useRef, useState, type ChangeEvent } from "react";
import { errorText } from "../api/client";
import { P2pApi, type Order, type Role } from "../api/p2p";
import { compressImage } from "../utils/image";
import { fmtLocal, fmtNum, statusText, TERMINAL } from "../utils/usdc";
import { OrderChat } from "./OrderChat";
import { ProofList } from "./ProofList";
import { Alert, Badge, Loading } from "./ui";

function guide(o: Order, role: Role): string {
  const buy = o.type === "BUY_USDC";
  const local = fmtLocal(o.local_amount, o.currency);
  switch (o.status) {
    case "OPEN":
      return role === "user"
        ? "A procurar um parceiro. Os parceiros disponíveis foram avisados e o primeiro a aceitar fica com o pedido."
        : "Pedido disponível. Aceite para ficar com ele.";
    case "ASSIGNED":
      if (buy) return role === "user"
        ? `Um parceiro aceitou. Pague ${local} com os dados abaixo e toque em “Já paguei”: vai ser pedido o comprovativo.`
        : `Aceitou o pedido (o seu USDC ficou retido). Aguarde o pagamento de ${local}.`;
      return role === "user"
        ? `Um parceiro aceitou. Vai pagar-lhe ${local} nos dados que indicou. Aguarde.`
        : `Pague ${local} ao cliente nos dados abaixo e toque em “Já paguei”: vai ser pedido o comprovativo.`;
    case "PAID":
      if (buy) return role === "user"
        ? "Pagamento e comprovativo enviados. O parceiro tem de confirmar a receção; se não o fizer a tempo, a equipa analisa e o saldo dele é congelado."
        : `O cliente marcou o pagamento e enviou o comprovativo. Confirme só depois de receber ${local}. Se não confirmar a tempo, o seu saldo é congelado automaticamente.`;
      return role === "user"
        ? `O parceiro marcou o pagamento. Confirme só depois de receber ${local}.`
        : "Pagamento marcado. Aguarde a confirmação do cliente.";
    case "COMPLETED": return "Operação concluída.";
    case "CANCELLED": return o.cancel_reason ? `Cancelada: ${o.cancel_reason}` : "Cancelada.";
    case "EXPIRED": return "Nenhum parceiro aceitou a tempo. Pode tentar de novo.";
    case "DISPUTED": return "Em disputa. A equipa vai analisar os comprovativos e a conversa e decidir.";
    default: return "";
  }
}

export function OrderView({ order, role, onChange }: { order: Order; role: Role; onChange: () => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [disputing, setDisputing] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [proofKey, setProofKey] = useState("0");
  const fileRef = useRef<HTMLInputElement>(null);

  async function act(fn: () => Promise<unknown>) {
    setBusy(true); setErr(null);
    try { await fn(); setDisputing(false); setReason(""); onChange(); } catch (e) { setErr(errorText(e)); } finally { setBusy(false); }
  }
  /** "Já paguei": pede o comprovativo, envia-o e só depois marca como pago. */
  async function onProofPicked(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    await act(async () => {
      const small = await compressImage(file);
      await P2pApi.uploadProof(order.id, small);
      setProofKey(String(Date.now()));
      await P2pApi.paid(order.id);
    });
  }

  const buy = order.type === "BUY_USDC";
  const payer: Role = buy ? "user" : "partner";
  const receiver: Role = buy ? "partner" : "user";
  const details = order.payment_details ? Object.entries(order.payment_details) : [];
  const showDetails = details.length > 0 && order.partner_assigned && !TERMINAL.includes(order.status);
  const payerInfo = order.payer_details ? Object.entries(order.payer_details) : [];
  const showPayer = payerInfo.length > 0 && role === "partner" && buy && !TERMINAL.includes(order.status);
  const canMarkPaid = order.status === "ASSIGNED" && role === payer;
  const canConfirm = order.status === "PAID" && role === receiver;
  const canCancel = role === "user" && (order.status === "OPEN" || order.status === "ASSIGNED");
  const canDispute = order.status === "ASSIGNED" || order.status === "PAID";
  const hasChat = order.partner_assigned;
  const chatWritable = ["ASSIGNED", "PAID", "DISPUTED"].includes(order.status);
  const youReceive = buy && role === "user" ? `${fmtNum(Number(order.usdc_amount) - Number(order.fee_usdc))} USDC` : null;

  return (
    <div className="p2p-order">
      <div className="p2p-order-head">
        <strong>{buy ? "Depósito" : "Levantamento"} · {order.reference}</strong>
        <Badge status={order.status} />
      </div>
      <p className="p2p-note">{guide(order, role)}</p>
      <ul className="p2p-kv">
        <li><span>Valor em USDC</span><span>{fmtNum(order.usdc_amount)} USDC</span></li>
        <li><span>Taxa</span><span>{fmtNum(order.fee_usdc)} USDC</span></li>
        {youReceive && <li><span>Recebe na carteira</span><span>{youReceive}</span></li>}
        <li><span>Valor em {order.currency}</span><span>{fmtLocal(order.local_amount, order.currency)}</span></li>
        <li><span>Câmbio</span><span>1 USDC = {fmtNum(order.rate, 4)} {order.currency}</span></li>
        <li><span>Estado</span><span>{statusText(order.status)}</span></li>
        {order.pay_deadline_at && order.status === "ASSIGNED" && (
          <li><span>Pagar até</span><span>{new Date(order.pay_deadline_at).toLocaleString("pt-PT")}</span></li>
        )}
      </ul>
      {showDetails && (
        <>
          <strong>{role === payer ? "Dados para pagar" : "Dados de quem recebe"}</strong>
          <ul className="p2p-kv">
            {details.map(([k, v]) => <li key={k}><span>{k}</span><span>{String(v)}</span></li>)}
          </ul>
        </>
      )}
      {showPayer && (
        <>
          <strong>Dados de quem vai pagar (para reconhecer o pagamento)</strong>
          <ul className="p2p-kv">
            {payerInfo.map(([k, v]) => <li key={k}><span>{k}</span><span>{String(v)}</span></li>)}
          </ul>
        </>
      )}
      {hasChat && <ProofList orderId={order.id} refreshKey={`${order.status}-${proofKey}`} />}
      {err && <Alert kind="error">{err}</Alert>}
      <input ref={fileRef} type="file" accept="image/*,application/pdf" hidden onChange={(e) => void onProofPicked(e)} />
      <div className="p2p-actions">
        {canMarkPaid && <button disabled={busy} onClick={() => fileRef.current?.click()}>{busy ? "A enviar…" : "Já paguei"}</button>}
        {canConfirm && (
          <button disabled={busy} onClick={() => void act(() => P2pApi.confirm(order.id))}>
            {buy ? "Recebi o pagamento, libertar USDC" : "Recebi o pagamento"}
          </button>
        )}
        {canCancel && <button className="ghost" disabled={busy} onClick={() => void act(() => P2pApi.cancel(order.id))}>Cancelar</button>}
        {canDispute && !disputing && <button className="ghost" disabled={busy} onClick={() => setDisputing(true)}>Abrir disputa</button>}
        {hasChat && <button className="ghost" onClick={() => setChatOpen(!chatOpen)}>{chatOpen ? "Fechar conversa" : "Conversa"}</button>}
      </div>
      {canMarkPaid && <p className="muted">Ao tocar em “Já paguei” escolha a foto ou captura do comprovativo.</p>}
      {disputing && (
        <div className="p2p-field">
          <label htmlFor={`dispute-${order.id}`}>Explique o problema</label>
          <textarea id={`dispute-${order.id}`} rows={3} value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="p2p-actions">
            <button disabled={busy || reason.trim().length < 3} onClick={() => void act(() => P2pApi.dispute(order.id, reason.trim()))}>Enviar disputa</button>
            <button className="ghost" onClick={() => setDisputing(false)}>Voltar</button>
          </div>
        </div>
      )}
      {hasChat && chatOpen && <OrderChat orderId={order.id} role={role} canWrite={chatWritable} />}
    </div>
  );
}

/** Carrega e atualiza uma ordem a cada 6 s até terminar. */
export function OrderLive({ id }: { id: string }) {
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    try { setOrder(await P2pApi.order(id)); setError(null); } catch (e) { setError(errorText(e)); }
  }, [id]);
  useEffect(() => {
    void load();
    const t = setInterval(() => void load(), 6000);
    return () => clearInterval(t);
  }, [load]);
  if (error && !order) return <Alert kind="error">{error}</Alert>;
  if (!order) return <Loading />;
  return <OrderView order={order} role={order.role ?? "user"} onChange={() => void load()} />;
}
