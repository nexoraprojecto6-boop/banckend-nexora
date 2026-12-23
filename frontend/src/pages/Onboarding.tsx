import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { errorText } from "../api/client";
import { OnboardingApi, type Country } from "../api/onboarding";
import { useAuth } from "../auth/AuthContext";
import { Alert, Input, Loading, Select } from "../components/ui";
import { useLoad } from "../utils/hooks";

function CountryPicker({ label, value, onChange, list }: { label: string; value: string; onChange: (c: string) => void; list: Country[] }) {
  const [q, setQ] = useState("");
  const shown = useMemo(() => {
    const s = q.trim().toLowerCase();
    return s ? list.filter((c) => c.name.toLowerCase().includes(s) || c.code.toLowerCase() === s) : list;
  }, [q, list]);
  return (
    <>
      <div className="p2p-field">
        <label htmlFor={`q-${label}`}>Pesquisar país</label>
        <input id={`q-${label}`} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Escreva para filtrar" />
      </div>
      <Select label={label} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Selecione…</option>
        {shown.map((c) => <option key={c.code} value={c.code}>{c.name}</option>)}
      </Select>
    </>
  );
}

/** Registo em etapas: 1) país de residência, 2) dados pessoais e termos. */
export function OnboardingPage() {
  const { user, setUser, logout } = useAuth();
  const nav = useNavigate();
  const countries = useLoad(() => OnboardingApi.countries());
  const allCountries = useLoad(() => OnboardingApi.countries(true));
  const cfg = useLoad(() => OnboardingApi.config());
  const hasCountry = !!user && user.country !== "ZZ";
  const [step, setStep] = useState<1 | 2>(hasCountry ? 2 : 1);
  const [country, setCountry] = useState(hasCountry ? (user?.country ?? "") : "");
  const [f, setF] = useState({ first_name: "", last_name: "", phone: "", birth_date: "", birth_country: "" });
  const [terms, setTerms] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => { if (user?.onboarding_completed) nav("/", { replace: true }); }, [user, nav]);
  if (!user) return null;
  if (countries.loading || allCountries.loading || !countries.data || !allCountries.data) return <main className="center"><Loading /></main>;
  const chosen = countries.data.find((c) => c.code === country);
  const minAge = cfg.data?.min_age ?? 18;

  async function saveCountry(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null);
    try { setUser(await OnboardingApi.setCountry(country)); setStep(2); } catch (ex) { setErr(errorText(ex)); } finally { setBusy(false); }
  }
  async function saveProfile(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null);
    try {
      setUser(await OnboardingApi.profile({ ...f, accept_terms: terms }));
      nav("/", { replace: true });
    } catch (ex) { setErr(errorText(ex)); } finally { setBusy(false); }
  }
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  return (
    <main className="center">
      <div className="auth-box">
        <div className="brand big">VERTIL <b>PAY</b></div>
        <p className="muted">Passo {step} de 2</p>
        {err && <Alert kind="error">{err}</Alert>}
        {step === 1 ? (
          <form onSubmit={saveCountry}>
            <h1>Onde vive?</h1>
            <p className="muted">O país de residência define a moeda, o câmbio e os métodos de pagamento disponíveis.</p>
            <CountryPicker label="País de residência" value={country} onChange={setCountry} list={countries.data} />
            {chosen && <Alert kind="info">Moeda local: <strong>{chosen.currency}</strong></Alert>}
            <button disabled={busy || !country}>Continuar</button>
          </form>
        ) : (
          <form onSubmit={saveProfile}>
            <h1>Os seus dados</h1>
            <Input label="Nome" value={f.first_name} onChange={set("first_name")} required />
            <Input label="Apelido" value={f.last_name} onChange={set("last_name")} required />
            <Input label="Telefone" type="tel" value={f.phone} onChange={set("phone")} required
              placeholder={chosen?.dial ? `+${chosen.dial} …` : "+…"} hint="Número válido, com indicativo do país." />
            <Input label="Data de nascimento" type="date" value={f.birth_date} onChange={set("birth_date")} required
              hint={`É necessário ter pelo menos ${minAge} anos.`} />
            <CountryPicker label="País de nascimento" value={f.birth_country}
              onChange={(c) => setF({ ...f, birth_country: c })} list={allCountries.data} />
            <label className="p2p-check">
              <input type="checkbox" checked={terms} onChange={(e) => setTerms(e.target.checked)} />
              <span>Li e aceito os <a href="/terms" target="_blank" rel="noreferrer">termos e condições</a>.</span>
            </label>
            <button disabled={busy || !terms || !f.birth_country}>Concluir registo</button>
            <p className="links"><button type="button" className="ghost" onClick={() => void logout()}>Sair</button></p>
          </form>
        )}
      </div>
    </main>
  );
}
