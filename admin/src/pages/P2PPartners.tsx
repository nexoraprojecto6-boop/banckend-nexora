import { useCallback, useEffect, useState } from "react";
import { P2P, type P2PPartner } from "../api/admin";
import { Alert } from "../components/ui";

const errText = (e: unknown): string => (e instanceof Error ? e.message : "Erro inesperado.");

export function P2PPartnersPage() {
  const [items, setItems] = useState<P2PPartner[]>([]);
  const [status, setStatus] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try { setItems(await P2P.partners(status || undefined)); setErr(null); } catch (e) { setErr(errText(e)); }
  }, [status]);
  useEffect(() => { void load(); }, [load]);

  async function run(fn: () => Promise<unknown>) {
    setBusy(true); setErr(null);
    try { await fn(); setReason(""); await load(); } catch (e) { setErr(errText(e)); } finally { setBusy(false); }
  }
  return (
    <>
      <h1>Parceiros P2P</h1>
      {err && <Alert kind="error">{err}</Alert>}
      <div className="inline">
        <label>Estado
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Todos</option>
            <option value="APPLIED">Candidaturas</option>
            <option value="ACTIVE">Ativos</option>
            <option value="SUSPENDED">Suspensos</option>
            <option value="REJECTED">Rejeitados</option>
          </select>
        </label>
        <label>Motivo (rejeitar, suspender ou libertar saldo congelado: mín. 10 caracteres)
          <input value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
      </div>
      <table>
        <thead><tr><th>Parceiro</th><th>Estado</th><th>Online</th><th>Máx. por ordem</th><th>Limite diário</th><th>Ações</th></tr></thead>
        <tbody>
          {items.map((p) => (
            <tr key={p.id}>
              <td>{p.full_name ?? p.user_id}<br /><small>{p.email}</small></td>
              <td>{p.status}{p.reason ? ` (${p.reason})` : ""}{p.frozen_at ? <><br /><strong>CONGELADO {p.frozen_amount} USDC</strong><br /><small>{p.freeze_reason}</small></> : null}</td>
              <td>{p.online ? "sim" : "não"}</td>
              <td>{p.per_order_max_usdc}</td>
              <td>{p.daily_limit_usdc}</td>
              <td>
                {p.frozen_at && <button disabled={busy || reason.trim().length < 10} onClick={() => void run(() => P2P.unfreeze(p.id, reason.trim()))}>Libertar saldo (auditado)</button>}{" "}
                {!p.frozen_at && p.status !== "ACTIVE" && p.status !== "REJECTED" && <button disabled={busy} onClick={() => void run(() => P2P.approve(p.id))}>Aprovar</button>}{" "}
                {p.status !== "ACTIVE" && p.status !== "REJECTED" && <button className="ghost" disabled={busy || reason.trim().length < 3} onClick={() => void run(() => P2P.reject(p.id, reason.trim()))}>Rejeitar</button>}{" "}
                {p.status === "ACTIVE" && <button className="ghost" disabled={busy || reason.trim().length < 3} onClick={() => void run(() => P2P.suspend(p.id, reason.trim()))}>Suspender</button>}
              </td>
            </tr>
          ))}
          {items.length === 0 && <tr><td colSpan={6}>Sem parceiros.</td></tr>}
        </tbody>
      </table>
      <p className="muted">Para aprovar, o parceiro tem de ter o saldo mínimo em USDC. Saldo congelado só se liberta depois de resolver as disputas abertas e fica registado na auditoria.</p>
    </>
  );
}
