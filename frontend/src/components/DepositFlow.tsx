import { useMemo, useRef, useState } from "react";
import { errorText } from "../api/client";
import { OnboardingApi } from "../api/onboarding";
import { P2pApi, type Category, type Method } from "../api/p2p";
import { useAuth } from "../auth/AuthContext";
import { useLoad } from "../utils/hooks";
import { currencySymbol, displayCurrencyOf, fmtNum, newKey } from "../utils/usdc";
import { OrderLive } from "./OrderView";
import { PhoneVerify } from "./PhoneVerify";
import { Alert, Card, Loading } from "./ui";

const CATS: [Category, string][] = [
  ["BANK", "Bancos"], ["MOBILE_WALLET", "Carteiras móveis"], ["EWALLET", "Carteiras digitais"], ["CRYPTO", "Criptomoedas"],
];
const FIELDS: Record<Category, [string, string][]> = {
  BANK: [["Nome do titular da conta", "required"], ["Últimos dígitos da conta (opcional)", ""]],
  MOBILE_WALLET: [["Nome do titular", "required"], ["Número da carteira", "required"]],
  EWALLET: [["Nome ou ID da conta", "required"], ["Email ou telefone da conta (opcional)", ""]],
  CRYPTO: [["Endereço de origem (opcional)", ""]],
};
type Step = "amount" | "method" | "details" | "confirm";
const STEPS: [Step, string][] = [["amount", "Valor"], ["method", "Método"], ["details", "Dados"], ["confirm", "Confirmar"]];

export function DepositFlow() {
  const { user } = useAuth();
  const methods = useLoad(() => P2pApi.methods());
  const rates = useLoad(() => P2pApi.rates());
  const countries = useLoad(() => OnboardingApi.countries(true));
  const [step, setStep] = useState<Step>("amount");
  const [amount, setAmount] = useState("");
  const [cat, setCat] = useState<Category>("BANK");
  const [search, setSearch] = useState("");
  const [picked, setPicked] = useState<Method | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [orderId, setOrderId] = useState<string | null>(null);
  const [notified, setNotified] = useState<number | null>(null);
  const keyRef = useRef(newKey());

  const myCountry = user?.country ?? "";
  const nameOf = (code: string) => (code === "ZZ" ? "Global" : countries.data?.find((c) => c.code === code)?.name ?? code);
  const rateOf = (cur: string) => (cur === "USDC" ? 1 : Number(rates.data?.rates.find((r) => r.currency === cur)?.per_usdc ?? 0));
  const spreadOf = (cur: string) => (rates.data?.rates.find((r) => r.currency === cur)?.spread_bps ?? 0) / 10000;
  const amountNum = Number(amount);
  const myCur = displayCurrencyOf(user);
  const myEstimate = amountNum > 0 && myCur && rateOf(myCur) > 0 ? amountNum * rateOf(myCur) : null;

  const list = useMemo(() => {
    const all = (methods.data ?? []).filter((m) => m.category === cat);
    const s = search.trim().toLowerCase();
    if (s.length >= 2) {  // pesquisa: mostra métodos de qualquer país
      const hit = all.filter((m) => `${m.name} ${m.currency} ${m.network ?? ""} ${nameOf(m.country)}`.toLowerCase().includes(s));
      return { mine: hit.filter((m) => m.country === myCountry), global: hit.filter((m) => m.country === "ZZ"),
        others: hit.filter((m) => m.country !== myCountry && m.country !== "ZZ") };
    }
    return { mine: all.filter((m) => m.country === myCountry), global: all.filter((m) => m.country === "ZZ"), others: [] };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [methods.data, cat, search, myCountry, countries.data]);

  if (orderId) {
    return (
      <>
        {notified === 0 && <Alert kind="warn">Nenhum parceiro está online para este método agora. O pedido continua aberto por alguns minutos.</Alert>}
        <OrderLive id={orderId} />
        <button className="ghost" onClick={() => { setOrderId(null); setStep("amount"); setAmount(""); setPicked(null); setValues({}); }}>Novo depósito</button>
      </>
    );
  }
  if (methods.loading || rates.loading) return <Loading />;
  if (methods.error) return <Alert kind="error">{methods.error}</Alert>;

  const fields = picked ? FIELDS[picked.category] : [];
  const detailsOk = fields.every(([label, req]) => req !== "required" || (values[label] ?? "").trim().length > 0);
  const pickedRate = picked ? rateOf(picked.currency) : 0;
  const pickedEstimate = picked && pickedRate > 0 && amountNum > 0 ? amountNum * pickedRate * (1 + spreadOf(picked.currency)) : null;

  async function submit() {
    if (!picked) return;
    setBusy(true); setErr(null);
    try {
      const details: Record<string, string> = {};
      fields.forEach(([label]) => { if ((values[label] ?? "").trim()) details[label] = values[label].trim(); });
      if (picked.network) details["Rede"] = picked.network;
      const order = await P2pApi.createOrder({ type: "BUY_USDC", usdc_amount: amount, currency: picked.currency,
        method_id: picked.id, payer_details: details }, keyRef.current);
      setNotified(order.partners_notified ?? null);
      setOrderId(order.id);
      keyRef.current = newKey();
    } catch (e) { setErr(errorText(e)); } finally { setBusy(false); }
  }

  const option = (m: Method) => (
    <button key={m.id} type="button" className={`p2p-option${picked?.id === m.id ? " selected" : ""}`} onClick={() => setPicked(m)}>
      <span>{m.name}<small>{m.network ? `${m.network} · ` : ""}{nameOf(m.country)} · {m.currency}</small></span>
      <span>{rateOf(m.currency) > 0 ? `1 USDC = ${fmtNum(rateOf(m.currency), rateOf(m.currency) >= 100 ? 0 : 2)} ${currencySymbol(m.currency)}` : "sem cotação"}</span>
    </button>
  );
  const section = (title: string, items: Method[]) => items.length > 0 && (
    <>
      <div className="p2p-section">{title}</div>
      {items.map(option)}
    </>
  );

  return (
    <>
      <div className="p2p-steps">
        {STEPS.map(([s, label]) => <span key={s} className={s === step ? "on" : ""}>{label}{s !== "confirm" ? " ›" : ""}</span>)}
      </div>
      {err && <Alert kind="error">{err}</Alert>}

      {step === "amount" && (
        <Card title="Quanto quer adicionar?">
          <div className="p2p-field">
            <label htmlFor="dep-amount">Valor em USDC</label>
            <input id="dep-amount" inputMode="decimal" value={amount} placeholder="0.00"
              onChange={(e) => setAmount(e.target.value.replace(",", "."))} />
          </div>
          {myEstimate !== null && <p className="p2p-note">≈ <strong>{fmtNum(myEstimate)} {myCur}</strong> ao câmbio da app</p>}
          {amountNum > 0 && myCur && myCur !== "USDC" && rateOf(myCur) === 0 && <Alert kind="warn">Ainda não há cotação para {myCur}.</Alert>}
          <button disabled={!(amountNum > 0)} onClick={() => setStep("method")}>Prosseguir</button>
        </Card>
      )}

      {step === "method" && (
        <Card title="Como vai pagar?">
          <div className="p2p-tabs">
            {CATS.map(([c, label]) => (
              <button key={c} type="button" className={c === cat ? "" : "ghost"} onClick={() => { setCat(c); setPicked(null); }}>{label}</button>
            ))}
          </div>
          <div className="p2p-field">
            <label htmlFor="dep-search">Pesquisar (nome, país ou rede)</label>
            <input id="dep-search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Ex.: Moçambique, M-Pesa, TRC-20" />
          </div>
          {section(`No seu país (${nameOf(myCountry)})`, list.mine)}
          {section("Globais", list.global)}
          {section("Outros países", list.others)}
          {list.mine.length + list.global.length + list.others.length === 0 && (
            <p className="muted">{search.trim().length >= 2 ? "Nenhum método encontrado." : "Sem métodos do seu país nesta categoria. Pesquise por nome ou país para ver outros."}</p>
          )}
          {picked && picked.country !== myCountry && picked.country !== "ZZ" && (
            <p className="p2p-note">O pedido será enviado a parceiros disponíveis em <strong>{nameOf(picked.country)}</strong>.</p>
          )}
          {picked && pickedRate === 0 && <Alert kind="warn">Este método ainda não tem cotação de câmbio e não pode ser usado.</Alert>}
          <div className="p2p-actions">
            <button className="ghost" onClick={() => setStep("amount")}>Voltar</button>
            <button disabled={!picked || pickedRate === 0} onClick={() => setStep("details")}>Prosseguir</button>
          </div>
        </Card>
      )}

      {step === "details" && picked && (
        <Card title={`Dados do pagamento · ${picked.name}`}>
          <p className="muted">Estes dados ajudam o parceiro a reconhecer o seu pagamento.</p>
          {picked.network && <p className="p2p-note">Rede: <strong>{picked.network}</strong>. Use só esta rede.</p>}
          {fields.map(([label, req]) => (
            <div className="p2p-field" key={label}>
              <label htmlFor={`f-${label}`}>{label}</label>
              <input id={`f-${label}`} value={values[label] ?? ""} required={req === "required"}
                onChange={(e) => setValues({ ...values, [label]: e.target.value })} />
            </div>
          ))}
          <div className="p2p-actions">
            <button className="ghost" onClick={() => setStep("method")}>Voltar</button>
            <button disabled={!detailsOk} onClick={() => setStep("confirm")}>Prosseguir</button>
          </div>
        </Card>
      )}

      {step === "confirm" && picked && (
        <>
          <PhoneVerify />
          <Card title="Confirmar pedido">
            <ul className="p2p-kv">
              <li><span>Recebe</span><span>{fmtNum(amount)} USDC (menos a taxa da operação)</span></li>
              <li><span>Método</span><span>{picked.name} · {nameOf(picked.country)}</span></li>
              <li><span>Cotação</span><span>1 USDC = {fmtNum(pickedRate, pickedRate >= 100 ? 0 : 2)} {picked.currency}</span></li>
              {pickedEstimate !== null && <li><span>Vai pagar (estimativa)</span><span>{fmtNum(pickedEstimate)} {picked.currency}</span></li>}
            </ul>
            <p className="muted">A app procura um parceiro disponível e o USDC só é libertado depois de o parceiro confirmar a receção.</p>
            <div className="p2p-actions">
              <button className="ghost" onClick={() => setStep("details")}>Voltar</button>
              <button disabled={busy} onClick={() => void submit()}>Submeter pedido</button>
            </div>
          </Card>
        </>
      )}
    </>
  );
}
