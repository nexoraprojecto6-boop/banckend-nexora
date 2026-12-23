import { useEffect, useState, type FormEvent } from "react";
import { P2P, type TestMode } from "../api/admin";
import { Alert } from "../components/ui";

const errText = (e: unknown): string => (e instanceof Error ? e.message : "Erro inesperado.");

export function P2PTestModePage() {
  const [mode, setMode] = useState<TestMode | null>(null);
  const [email, setEmail] = useState("");
  const [amount, setAmount] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  useEffect(() => { P2P.testMode().then(setMode).catch((e) => setErr(errText(e))); }, []);

  async function credit(e: FormEvent) {
    e.preventDefault(); setErr(null); setOk(null);
    try { const r = await P2P.testCredit(email, amount); setOk(`Creditados ${r.credited} USDC de teste a ${r.email}.`); setAmount(""); } catch (ex) { setErr(errText(ex)); }
  }
  return (
    <>
      <h1>Modo de teste</h1>
      {err && <Alert kind="error">{err}</Alert>}
      {mode && !mode.enabled && (
        <Alert kind="info">As funções de teste estão <strong>desligadas</strong> (TEST_FEATURES_ENABLED=false ou ambiente de produção). Este é o estado correto para o modo real.</Alert>
      )}
      {mode?.enabled && (
        <>
          <Alert kind="warn">Modo de teste LIGADO ({mode.environment}). O USDC creditado aqui <strong>não é dinheiro real</strong>. Para passar ao modo real: TEST_FEATURES_ENABLED=false, ENVIRONMENT=production e remova ADMIN_PASSWORD.</Alert>
          {ok && <Alert kind="success">{ok}</Alert>}
          <form onSubmit={credit} className="inline">
            <label>Email do utilizador<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
            <label>USDC de teste (máx. {mode.max_credit_usdc})<input value={amount} onChange={(e) => setAmount(e.target.value.replace(",", "."))} inputMode="decimal" required /></label>
            <button>Creditar</button>
          </form>
          <p className="muted">Limite acumulado por utilizador: {mode.user_cap_usdc} USDC. Cada crédito fica na auditoria.</p>
        </>
      )}
    </>
  );
}
