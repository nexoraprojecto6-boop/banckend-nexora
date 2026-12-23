import { useCallback, useEffect, useState, type FormEvent } from "react";
import { errorText } from "../api/client";
import { P2pApi } from "../api/p2p";
import { OrderView } from "../components/OrderView";
import { Alert, Badge, Card, Loading, Select } from "../components/ui";
import { useLoad } from "../utils/hooks";
import { fmtLocal, fmtNum, fmtUsdc, parseDetails, statusText, TERMINAL } from "../utils/usdc";

export function PartnerPage() {
  const me = useLoad(() => P2pApi.partnerMe());
  const wallet = useLoad(() => P2pApi.wallet());
  const methods = useLoad(() => P2pApi.methods());
  const { reload: reloadMe } = me;
  const profile = me.data?.partner ?? null;
  const active = profile?.status === "ACTIVE";
  const online = !!profile?.online;
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function act(fn: () => Promise<unknown>) {
    setBusy(true); setErr(null);
    try { await fn(); reloadMe(); } catch (e) { setErr(errorText(e)); } finally { setBusy(false); }
  }
  // sinal de vida: sem ele o parceiro deixa de receber pedidos
  useEffect(() => {
    if (!online) return;
    const t = setInterval(() => { void P2pApi.partnerHeartbeat().catch(() => undefined); }, 60000);
    return () => clearInterval(t);
  }, [online]);

  if (me.loading && !me.data) return <Loading />;
  return (
    <>
      <h1>Parceiro P2P</h1>
      {me.error && <Alert kind="error">{me.error}</Alert>}
      {err && <Alert kind="error">{err}</Alert>}
      {me.data && !profile && (
        <Card title="Ser parceiro">
          <p>Parceiros entregam USDC a quem deposita e pagam em moeda local a quem levanta, e recebem comissão por cada operação.</p>
          <ul className="p2p-kv">
            <li><span>Identidade</span><span>verificada</span></li>
            <li><span>Saldo mínimo em USDC</span><span>{fmtUsdc(me.data.min_balance_usdc)}</span></li>
            <li><span>Aprovação</span><span>pela equipa VERTIL PAY</span></li>
          </ul>
          <button disabled={busy} onClick={() => void act(() => P2pApi.partnerApply())}>Candidatar-me</button>
        </Card>
      )}
      {me.data && profile && (
        <Card title="O seu estado">
          <p><Badge status={profile.status} /> {statusText(profile.status)}</p>
          {profile.frozen_at && (
            <Alert kind="error">
              Saldo congelado ({fmtUsdc(profile.frozen_amount)}): {profile.freeze_reason}. Só a administração o pode libertar,
              depois de analisar as disputas. Use o suporte.
            </Alert>
          )}
          {profile.reason && !profile.frozen_at && <Alert kind="warn">{profile.reason}</Alert>}
          {profile.status === "APPLIED" && <p className="muted">A candidatura está em análise. Entretanto adicione os métodos que atende e mantenha pelo menos {fmtUsdc(me.data.min_balance_usdc)} na carteira.</p>}
          {wallet.data && <p className="muted">Saldo disponível: {fmtUsdc(wallet.data.available)}</p>}
          <ul className="p2p-kv">
            <li><span>Máximo por ordem</span><span>{fmtUsdc(profile.per_order_max_usdc)}</span></li>
            <li><span>Limite diário</span><span>{fmtUsdc(profile.daily_limit_usdc)}</span></li>
          </ul>
          {active && (
            <button disabled={busy} onClick={() => void act(() => P2pApi.partnerOnline(!online))}>
              {online ? "Ficar offline" : "Ficar online"}
            </button>
          )}
        </Card>
      )}
      {profile && profile.status !== "REJECTED" && (
        <MethodForm onSaved={() => reloadMe()} methods={methods.data ?? []} current={me.data?.methods ?? []} />
      )}
      {active && <Requests online={online} />}
      {profile && <MyOrders />}
    </>
  );
}

function MethodForm({ methods, current, onSaved }: {
  methods: { id: string; name: string; country: string; currency: string }[];
  current: { method_id: string; min_local: string; max_local: string; active: boolean }[];
  onSaved: () => void;
}) {
  const [methodId, setMethodId] = useState("");
  const [details, setDetails] = useState("");
  const [min, setMin] = useState("");
  const [max, setMax] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState(false);
  const chosen = methods.find((m) => m.id === methodId) ?? methods[0];

  async function save(e: FormEvent) {
    e.preventDefault();
    if (!chosen) return;
    setBusy(true); setErr(null); setOk(false);
    try {
      await P2pApi.partnerAddMethod({ method_id: chosen.id, details: parseDetails(details), min_local: min, max_local: max });
      setOk(true); setDetails(""); onSaved();
    } catch (ex) { setErr(errorText(ex)); } finally { setBusy(false); }
  }
  return (
    <Card title="Métodos que atende">
      {current.length > 0 && (
        <ul className="p2p-kv">
          {current.map((c) => {
            const m = methods.find((x) => x.id === c.method_id);
            return <li key={c.method_id}><span>{m ? `${m.name} (${m.currency})` : c.method_id}</span><span>{fmtNum(c.min_local)} a {fmtNum(c.max_local)}</span></li>;
          })}
        </ul>
      )}
      <form onSubmit={save}>
        {err && <Alert kind="error">{err}</Alert>}
        {ok && <Alert kind="success">Método guardado.</Alert>}
        <Select label="Método" value={chosen?.id ?? ""} onChange={(e) => setMethodId(e.target.value)}>
          {methods.map((m) => <option key={m.id} value={m.id}>{m.country} · {m.name} ({m.currency})</option>)}
        </Select>
        <div className="p2p-field">
          <label htmlFor="pm-details">Dados para o cliente lhe pagar (uma linha por dado)</label>
          <textarea id="pm-details" rows={4} value={details} onChange={(e) => setDetails(e.target.value)} required />
        </div>
        <div className="p2p-row">
          <div className="p2p-field"><label htmlFor="pm-min">Mínimo por ordem{chosen ? ` (${chosen.currency})` : ""}</label>
            <input id="pm-min" inputMode="decimal" value={min} onChange={(e) => setMin(e.target.value.replace(",", "."))} required /></div>
          <div className="p2p-field"><label htmlFor="pm-max">Máximo por ordem</label>
            <input id="pm-max" inputMode="decimal" value={max} onChange={(e) => setMax(e.target.value.replace(",", "."))} required /></div>
        </div>
        <button disabled={busy || !chosen}>Guardar método</button>
      </form>
    </Card>
  );
}

function Requests({ online }: { online: boolean }) {
  const reqs = useLoad(() => P2pApi.partnerRequests());
  const { reload } = reqs;
  const [err, setErr] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  useEffect(() => {
    const t = setInterval(() => reload(), 6000);
    return () => clearInterval(t);
  }, [reload]);

  async function accept(id: string) {
    setBusyId(id); setErr(null);
    try { await P2pApi.partnerAccept(id); } catch (e) { setErr(errorText(e)); } finally { setBusyId(null); reload(); }
  }
  return (
    <Card title="Pedidos recebidos">
      {!online && <Alert kind="warn">Está offline: só recebe pedidos novos quando ficar online.</Alert>}
      {err && <Alert kind="error">{err}</Alert>}
      {reqs.loading && !reqs.data ? <Loading /> : reqs.data && reqs.data.length === 0 ? <p className="muted">Sem pedidos no momento.</p> : (
        <ul className="list">
          {reqs.data?.map((o) => (
            <li key={o.id}>
              <span>{o.type === "BUY_USDC" ? "Cliente quer comprar USDC" : "Cliente quer vender USDC"}
                <small>{fmtUsdc(o.usdc_amount)} · {fmtLocal(o.local_amount, o.currency)}</small></span>
              <span><button disabled={busyId === o.id} onClick={() => void accept(o.id)}>Aceitar</button></span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function MyOrders() {
  const orders = useLoad(() => P2pApi.partnerOrders());
  const { reload } = orders;
  const refresh = useCallback(() => reload(), [reload]);
  useEffect(() => {
    const t = setInterval(refresh, 6000);
    return () => clearInterval(t);
  }, [refresh]);
  const open = orders.data?.filter((o) => !TERMINAL.includes(o.status)) ?? [];
  const done = orders.data?.filter((o) => TERMINAL.includes(o.status)).slice(0, 5) ?? [];
  return (
    <>
      <h2>Ordens em curso</h2>
      {orders.loading && !orders.data ? <Loading /> : open.length === 0 ? <p className="muted">Nenhuma ordem em curso.</p> : (
        open.map((o) => <OrderView key={o.id} order={o} role="partner" onChange={refresh} />)
      )}
      {done.length > 0 && (
        <Card title="Concluídas recentemente">
          <ul className="list">
            {done.map((o) => (
              <li key={o.id}><span>{o.reference}<small>{fmtLocal(o.local_amount, o.currency)}</small></span><span>{fmtUsdc(o.usdc_amount)} <Badge status={o.status} /></span></li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}
