import { useState } from "react";
import { P2P, type Diagnostics, type ReconResult } from "../api/admin";
import { Alert } from "../components/ui";

const errText = (e: unknown): string => (e instanceof Error ? e.message : "Erro inesperado.");

export function P2PReconciliationPage() {
  const [res, setRes] = useState<ReconResult | null>(null);
  const [diag, setDiag] = useState<Diagnostics | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [reason, setReason] = useState("");

  async function run() {
    setBusy(true); setErr(null); setOk(null);
    try { setRes(await P2P.reconcile()); setDiag(await P2P.diagnostics()); } catch (e) { setErr(errText(e)); } finally { setBusy(false); }
  }
  async function release(walletId: string, amount: string) {
    setBusy(true); setErr(null); setOk(null);
    try { const r = await P2P.releaseOrphan(walletId, amount, reason.trim()); setOk(`Libertado ${r.released} USDC.`); setReason(""); setRes(await P2P.reconcile()); } catch (e) { setErr(errText(e)); } finally { setBusy(false); }
  }
  return (
    <>
      <h1>Reconciliação P2P</h1>
      <p className="muted">Compara o USDC retido em cada carteira com as ordens abertas e os saldos congelados, confirma os lançamentos de cada ordem e o equilíbrio do razão. Qualquer ajuste é manual, com motivo e auditoria.</p>
      {err && <Alert kind="error">{err}</Alert>}
      {ok && <Alert kind="success">{ok}</Alert>}
      <button disabled={busy} onClick={() => void run()}>Executar reconciliação</button>
      {diag && !diag.ok && <Alert kind="error">Faltam valores em constants.py: {diag.missing_constants.join(", ")}. O P2P não funciona sem eles.</Alert>}
      {diag && <p className="muted">Ambiente: {diag.environment} · Funções de teste: {diag.test_features ? "LIGADAS" : "desligadas"} · Telefone: {diag.phone_verification_mode}</p>}
      {res && (
        <>
          {res.ok ? <Alert kind="success">Sem desvios.</Alert> : <Alert kind="warn">{res.discrepancies.length} desvio(s) a analisar.</Alert>}
          {!res.ok && (
            <div className="inline">
              <label>Motivo do ajuste (mín. 10 caracteres)<input value={reason} onChange={(e) => setReason(e.target.value)} /></label>
            </div>
          )}
          <table>
            <thead><tr><th>Tipo</th><th>Detalhe</th><th>Ação</th></tr></thead>
            <tbody>
              {res.discrepancies.map((d, i) => (
                <tr key={i}>
                  <td>{d.kind}</td>
                  <td><small>{JSON.stringify(d)}</small></td>
                  <td>
                    {d.kind === "EXCESS_RESERVE" && (
                      <button disabled={busy || reason.trim().length < 10}
                        onClick={() => void release(String(d.wallet_id), String(d.diff))}>Libertar excesso</button>
                    )}
                  </td>
                </tr>
              ))}
              {res.discrepancies.length === 0 && <tr><td colSpan={3}>Nada a mostrar.</td></tr>}
            </tbody>
          </table>
        </>
      )}
    </>
  );
}
