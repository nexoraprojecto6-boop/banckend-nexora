import { useMemo, useRef, useState, type FormEvent } from "react";
import { errorText } from "../api/client";
import { P2pApi, type OrderType } from "../api/p2p";
import { useLoad } from "../utils/hooks";
import { fmtNum, newKey, parseDetails } from "../utils/usdc";
import { OrderLive } from "./OrderView";
import { Alert, Card, Loading, Select } from "./ui";

/** Formulário partilhado: depositar (BUY_USDC) e levantar (SELL_USDC) por P2P. */
export function OrderForm({ type }: { type: OrderType }) {
  const buy = type === "BUY_USDC";
  const methods = useLoad(() => P2pApi.methods());
  const rates = useLoad(() => P2pApi.rates());
  const [country, setCountry] = useState("");
  const [methodId, setMethodId] = useState("");
  const [amount, setAmount] = useState("");
  const [details, setDetails] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [orderId, setOrderId] = useState<string | null>(null);
  const [notified, setNotified] = useState<number | null>(null);
  const keyRef = useRef(newKey());

  const countries = useMemo(() => Array.from(new Set((methods.data ?? []).map((m) => m.country))), [methods.data]);
  const activeCountry = country || countries[0] || "";
  const list = (methods.data ?? []).filter((m) => m.country === activeCountry);
  const method = list.find((m) => m.id === methodId) ?? list[0];
  const rate = rates.data?.rates.find((r) => r.currency === method?.currency);
  const amountNum = Number(amount);
  let estimate: number | null = null;
  if (rate && amountNum > 0) {
    const spread = rate.spread_bps / 10000;
    estimate = amountNum * Number(rate.per_usdc) * (buy ? 1 + spread : 1 - spread);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!method) return;
    setBusy(true); setErr(null);
    try {
      const order = await P2pApi.createOrder({
        type, usdc_amount: amount, currency: method.currency, method_id: method.id,
        ...(buy ? {} : { receive_details: parseDetails(details) }),
      }, keyRef.current);
      setNotified(order.partners_notified ?? null);
      setOrderId(order.id);
      keyRef.current = newKey();
    } catch (ex) { setErr(errorText(ex)); } finally { setBusy(false); }
  }

  if (orderId) {
    return (
      <>
        {notified === 0 && (
          <Alert kind="warn">Nenhum parceiro está online para este método agora. O pedido continua aberto por alguns minutos.</Alert>
        )}
        <OrderLive id={orderId} />
        <button className="ghost" onClick={() => { setOrderId(null); setAmount(""); setDetails(""); }}>Novo pedido</button>
      </>
    );
  }
  if (methods.loading || rates.loading) return <Loading />;
  if (methods.error) return <Alert kind="error">{methods.error}</Alert>;
  if (!methods.data?.length) return <Alert kind="warn">Ainda não há métodos de pagamento disponíveis. Tente mais tarde.</Alert>;

  return (
    <Card title={buy ? "Adicionar USDC" : "Vender USDC e receber em moeda local"}>
      <form onSubmit={submit}>
        {err && <Alert kind="error">{err}</Alert>}
        <Select label="País" value={activeCountry} onChange={(e) => { setCountry(e.target.value); setMethodId(""); }}>
          {countries.map((c) => <option key={c} value={c}>{c}</option>)}
        </Select>
        <Select label="Método de pagamento" value={method?.id ?? ""} onChange={(e) => setMethodId(e.target.value)}>
          {list.map((m) => <option key={m.id} value={m.id}>{m.name} ({m.currency})</option>)}
        </Select>
        <div className="p2p-field">
          <label htmlFor="usdc-amount">Valor em USDC</label>
          <input id="usdc-amount" inputMode="decimal" value={amount} placeholder="0.00"
            onChange={(e) => setAmount(e.target.value.replace(",", "."))} required />
        </div>
        {estimate !== null && method && (
          <p className="p2p-note">
            {buy ? "Vai pagar cerca de" : "Vai receber cerca de"} <strong>{fmtNum(estimate)} {method.currency}</strong>{" "}
            (estimativa; o valor final aparece no pedido, já com a taxa da operação).
          </p>
        )}
        {!buy && (
          <div className="p2p-field">
            <label htmlFor="receive">Onde quer receber (uma linha por dado, ex.: “Banco: BAI”)</label>
            <textarea id="receive" rows={4} value={details} onChange={(e) => setDetails(e.target.value)} required />
          </div>
        )}
        <button disabled={busy || !method || !(amountNum > 0)}>{buy ? "Pedir USDC" : "Vender USDC"}</button>
      </form>
    </Card>
  );
}
