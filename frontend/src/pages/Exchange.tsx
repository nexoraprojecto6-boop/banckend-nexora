import { useState, type FormEvent } from "react";
import { errorText } from "../api/client";
import { P2pApi } from "../api/p2p";
import { useAuth } from "../auth/AuthContext";
import { Alert, Card, Loading, Select } from "../components/ui";
import { useLoad } from "../utils/hooks";
import { displayCurrencyOf, fmtNum } from "../utils/usdc";

export function ExchangePage() {
  const { user } = useAuth();
  const rates = useLoad(() => P2pApi.rates());
  const [amount, setAmount] = useState("");
  const [from, setFrom] = useState("USDC");
  const [to, setTo] = useState("");
  const [result, setResult] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const codes = ["USDC", ...(rates.data?.rates.map((r) => r.currency) ?? [])];
  const mine = displayCurrencyOf(user);
  const target = to || (codes.includes(mine) && mine !== from ? mine : codes.find((c) => c !== from) || "USDC");

  async function convert(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null); setResult(null);
    try { setResult((await P2pApi.convert(amount, from, target)).result); } catch (ex) { setErr(errorText(ex)); } finally { setBusy(false); }
  }
  if (rates.loading) return <Loading />;
  return (
    <>
      <h1>Trocar</h1>
      <p className="muted">Converta valores ao câmbio fixo da app. O saldo da carteira é sempre em USDC.</p>
      {rates.error && <Alert kind="error">{rates.error}</Alert>}
      <Card title="Conversor">
        <form onSubmit={convert}>
          {err && <Alert kind="error">{err}</Alert>}
          <div className="p2p-row">
            <div className="p2p-field">
              <label htmlFor="ex-amount">Valor</label>
              <input id="ex-amount" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value.replace(",", "."))} required />
            </div>
            <Select label="De" value={from} onChange={(e) => setFrom(e.target.value)}>
              {codes.map((c) => <option key={c}>{c}</option>)}
            </Select>
            <Select label="Para" value={target} onChange={(e) => setTo(e.target.value)}>
              {codes.map((c) => <option key={c}>{c}</option>)}
            </Select>
          </div>
          <button disabled={busy || !(Number(amount) > 0)}>Converter</button>
        </form>
        {result !== null && <p className="p2p-big">{fmtNum(result)} {target}</p>}
      </Card>
    </>
  );
}
