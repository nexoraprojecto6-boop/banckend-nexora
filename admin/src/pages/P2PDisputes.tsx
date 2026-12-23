import { useCallback, useEffect, useState } from "react";
import { P2P, type P2PDispute, type P2PMessage, type P2PProofInfo } from "../api/admin";
import { Alert } from "../components/ui";

const errText = (e: unknown): string => (e instanceof Error ? e.message : "Erro inesperado.");

function Details({ orderId }: { orderId: string }) {
  const [msgs, setMsgs] = useState<P2PMessage[]>([]);
  const [proofs, setProofs] = useState<P2PProofInfo[]>([]);
  const [view, setView] = useState<{ url: string; pdf: boolean } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    P2P.messages(orderId).then(setMsgs).catch((e) => setErr(errText(e)));
    P2P.proofs(orderId).then(setProofs).catch((e) => setErr(errText(e)));
  }, [orderId]);
  useEffect(() => () => { if (view) URL.revokeObjectURL(view.url); }, [view]);
  async function open(p: P2PProofInfo) {
    try { setView({ url: URL.createObjectURL(await P2P.proofBlob(p.id)), pdf: p.content_type === "application/pdf" }); } catch (e) { setErr(errText(e)); }
  }
  return (
    <div>
      {err && <Alert kind="error">{err}</Alert>}
      <strong>Comprovativos</strong>
      <ul>{proofs.map((p) => <li key={p.id}>{p.uploader_role} · {p.created_at} <button className="ghost" onClick={() => void open(p)}>Ver</button></li>)}
        {proofs.length === 0 && <li>Nenhum comprovativo.</li>}</ul>
      {view && !view.pdf && <img src={view.url} alt="Comprovativo" className="proof-img" />}
      {view && view.pdf && <a href={view.url} target="_blank" rel="noreferrer">Abrir PDF</a>}
      <strong>Conversa</strong>
      <ul>{msgs.map((m) => <li key={m.id}><b>{m.sender_role === "user" ? "Cliente" : "Parceiro"}</b> ({m.created_at}): {m.body}</li>)}
        {msgs.length === 0 && <li>Sem mensagens.</li>}</ul>
    </div>
  );
}

export function P2PDisputesPage() {
  const [items, setItems] = useState<P2PDispute[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null);

  const load = useCallback(async () => {
    try { setItems(await P2P.disputes()); setErr(null); } catch (e) { setErr(errText(e)); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function run(fn: () => Promise<unknown>, msg: string) {
    setBusy(true); setErr(null); setOk(null);
    try { await fn(); setOk(msg); setNote(""); await load(); } catch (e) { setErr(errText(e)); } finally { setBusy(false); }
  }
  return (
    <>
      <h1>Disputas P2P</h1>
      {err && <Alert kind="error">{err}</Alert>}
      {ok && <Alert kind="success">{ok}</Alert>}
      <div className="inline">
        <label>Nota da decisão (opcional)<input value={note} onChange={(e) => setNote(e.target.value)} /></label>
        <button className="ghost" disabled={busy} onClick={() => void run(() => P2P.expire(), "Prazos aplicados.")}>Aplicar prazos agora</button>
      </div>
      <table>
        <thead><tr><th>Ordem</th><th>Valor</th><th>Motivo</th><th>Decisão</th></tr></thead>
        <tbody>
          {items.map((d) => (
            <>
              <tr key={d.id}>
                <td>{d.order?.reference ?? d.order_id}{d.auto ? <><br /><strong>AUTOMÁTICA</strong></> : null}<br /><small>{d.order?.type} · {d.order?.status}</small></td>
                <td>{d.order ? `${d.order.usdc_amount} USDC (${d.order.local_amount} ${d.order.currency})` : ""}</td>
                <td>{d.reason}</td>
                <td>
                  <button className="ghost" onClick={() => setOpen(open === d.id ? null : d.id)}>{open === d.id ? "Fechar" : "Ver provas e conversa"}</button>{" "}
                  <button disabled={busy} onClick={() => void run(() => P2P.resolve(d.id, "RELEASE", note), "Ordem concluída: USDC entregue ao comprador.")}>Concluir ordem</button>{" "}
                  <button className="ghost" disabled={busy} onClick={() => void run(() => P2P.resolve(d.id, "REFUND", note), "Ordem cancelada: USDC devolvido.")}>Reembolsar</button>
                </td>
              </tr>
              {open === d.id && <tr key={`${d.id}-d`}><td colSpan={4}><Details orderId={d.order_id} /></td></tr>}
            </>
          ))}
          {items.length === 0 && <tr><td colSpan={4}>Sem disputas abertas.</td></tr>}
        </tbody>
      </table>
      <p className="muted">“Concluir” entrega o USDC retido ao comprador (o parceiro recebe a comissão). “Reembolsar” cancela e liberta o USDC retido. Disputas automáticas vêm com o saldo do parceiro congelado: depois de decidir, liberte-o em “Parceiros P2P”.</p>
    </>
  );
}
