import { useCallback, useEffect, useState, type FormEvent } from "react";
import { P2P, type P2PMethod, type P2PRate } from "../api/admin";
import { Alert } from "../components/ui";

const errText = (e: unknown): string => (e instanceof Error ? e.message : "Erro inesperado.");

export function P2PRatesPage() {
  const [rates, setRates] = useState<P2PRate[]>([]);
  const [methods, setMethods] = useState<P2PMethod[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [cur, setCur] = useState("");
  const [rate, setRate] = useState("");
  const [spread, setSpread] = useState("100");
  const [m, setM] = useState({ code: "", name: "", country: "", currency: "", category: "BANK", network: "" });

  const load = useCallback(async () => {
    try {
      const [r, mm] = await Promise.all([P2P.rates(), P2P.methods()]);
      setRates(r.rates); setMethods(mm);
    } catch (e) { setErr(errText(e)); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function saveRate(e: FormEvent) {
    e.preventDefault(); setErr(null); setOk(null);
    try { await P2P.setRate(cur, rate, Number(spread)); setOk(`Taxa de ${cur.toUpperCase()} guardada.`); setCur(""); setRate(""); await load(); } catch (ex) { setErr(errText(ex)); }
  }
  async function seed() {
    setErr(null); setOk(null);
    try { const r = await P2P.seedCatalog(); setOk(`Catálogo inicial: ${r.created} criados, ${r.skipped} já existiam.`); await load(); } catch (ex) { setErr(errText(ex)); }
  }
  async function saveMethod(e: FormEvent) {
    e.preventDefault(); setErr(null); setOk(null);
    try { await P2P.createMethod({ ...m, network: m.network || undefined }); setOk(`Método ${m.name} criado.`); setM({ code: "", name: "", country: "", currency: "", category: "BANK", network: "" }); await load(); } catch (ex) { setErr(errText(ex)); }
  }
  return (
    <>
      <h1>Câmbio e métodos de pagamento</h1>
      {err && <Alert kind="error">{err}</Alert>}
      {ok && <Alert kind="success">{ok}</Alert>}

      <h2>Câmbio fixo (moeda local por 1 USDC)</h2>
      <table>
        <thead><tr><th>Moeda</th><th>Taxa</th><th>Margem (pontos base)</th></tr></thead>
        <tbody>
          {rates.map((r) => <tr key={r.currency}><td>{r.currency}</td><td>{r.per_usdc}</td><td>{r.spread_bps}</td></tr>)}
          {rates.length === 0 && <tr><td colSpan={3}>Ainda sem taxas.</td></tr>}
        </tbody>
      </table>
      <form onSubmit={saveRate} className="inline">
        <label>Moeda (ex.: AOA)<input value={cur} onChange={(e) => setCur(e.target.value)} maxLength={8} required /></label>
        <label>Taxa por 1 USDC<input value={rate} onChange={(e) => setRate(e.target.value.replace(",", "."))} inputMode="decimal" required /></label>
        <label>Margem (100 = 1%)<input value={spread} onChange={(e) => setSpread(e.target.value)} inputMode="numeric" required /></label>
        <button>Guardar taxa</button>
      </form>

      <h2>Métodos de pagamento</h2>
      <p className="muted">Use “Carregar catálogo inicial” para criar bancos, carteiras móveis, exchanges e cripto de Angola, Moçambique, Brasil, Portugal e Cabo Verde. Depois defina o câmbio de cada moeda (AOA, MZN, BRL, EUR, CVE, USDT).</p>
      <button className="ghost" onClick={() => void seed()}>Carregar catálogo inicial</button>
      <table>
        <thead><tr><th>Código</th><th>Nome</th><th>País</th><th>Moeda</th><th>Categoria</th></tr></thead>
        <tbody>
          {methods.map((x) => <tr key={x.id}><td>{x.code}</td><td>{x.name}</td><td>{x.country}</td><td>{x.currency}</td><td>{x.category}{x.network ? ` · ${x.network}` : ""}</td></tr>)}
          {methods.length === 0 && <tr><td colSpan={5}>Ainda sem métodos.</td></tr>}
        </tbody>
      </table>
      <form onSubmit={saveMethod} className="inline">
        <label>Código<input value={m.code} onChange={(e) => setM({ ...m, code: e.target.value })} required /></label>
        <label>Nome<input value={m.name} onChange={(e) => setM({ ...m, name: e.target.value })} required /></label>
        <label>País (AO)<input value={m.country} onChange={(e) => setM({ ...m, country: e.target.value })} maxLength={2} required /></label>
        <label>Moeda (AOA)<input value={m.currency} onChange={(e) => setM({ ...m, currency: e.target.value })} maxLength={8} required /></label>
        <label>Categoria
          <select value={m.category} onChange={(e) => setM({ ...m, category: e.target.value })}>
            <option value="BANK">Banco</option><option value="MOBILE_WALLET">Carteira móvel</option>
            <option value="EWALLET">Carteira digital</option><option value="CRYPTO">Cripto</option>
          </select>
        </label>
        <label>Rede (só cripto)<input value={m.network} onChange={(e) => setM({ ...m, network: e.target.value })} maxLength={32} /></label>
        <button>Criar método</button>
      </form>
    </>
  );
}
