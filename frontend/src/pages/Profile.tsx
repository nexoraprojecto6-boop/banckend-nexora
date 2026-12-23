import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { errorText } from "../api/client";
import { UserApi } from "../api/endpoints";
import { OnboardingApi } from "../api/onboarding";
import { P2pApi } from "../api/p2p";
import { useAuth } from "../auth/AuthContext";
import { Alert, Badge, Card, Select, label } from "../components/ui";
import { PhoneVerify } from "../components/PhoneVerify";
import { useLoad } from "../utils/hooks";

export function ProfilePage() {
  const { user, setUser, reloadUser } = useAuth();
  const rates = useLoad(() => P2pApi.rates());
  const [name, setName] = useState(user?.full_name ?? "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState(false);
  if (!user) return null;

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null); setOk(false);
    try { await UserApi.update({ full_name: name }); await reloadUser(); setOk(true); } catch (ex) { setErr(errorText(ex)); } finally { setBusy(false); }
  }
  async function changeDisplay(code: string) {
    setErr(null);
    try { setUser(await OnboardingApi.setDisplay(code || null)); } catch (ex) { setErr(errorText(ex)); }
  }
  return (
    <>
      <h1>Perfil</h1>
      {err && <Alert kind="error">{err}</Alert>}
      <div className="p2p-grid">
        <Card title="Dados pessoais">
          <form onSubmit={save}>
            {ok && <Alert kind="success">Dados atualizados.</Alert>}
            <div className="p2p-field"><label htmlFor="pf-name">Nome completo</label>
              <input id="pf-name" value={name} onChange={(e) => setName(e.target.value)} required /></div>
            <ul className="p2p-kv">
              <li><span>Email</span><span>{user.email}</span></li>
              <li><span>País de residência</span><span>{user.country}</span></li>
              <li><span>Telefone</span><span>{user.phone ?? "—"} {user.phone_verified ? "(verificado)" : ""}</span></li>
            </ul>
            <button disabled={busy}>Guardar</button>
          </form>
        </Card>
        <Card title="Moeda de visualização">
          <Select label="Mostrar valores em" value={user.display_currency ?? ""} onChange={(e) => void changeDisplay(e.target.value)}>
            <option value="">Moeda do meu país ({user.local_currency || "—"})</option>
            {rates.data?.rates.map((r) => <option key={r.currency} value={r.currency}>{r.currency}</option>)}
          </Select>
          <p className="muted">Usa o câmbio fixo da app e serve só para visualização. O saldo é sempre em USDC.</p>
        </Card>
        <Card title="Verificação e segurança">
          <p>Identidade: <Badge status={user.identity_status} /> {label(user.identity_status)}</p>
          <p>Autenticação em dois passos: {user.mfa_enabled ? "ativa" : "desligada"}</p>
          <div className="p2p-actions">
            <Link className="btn secondary" to="/identity">Identidade</Link>
            <Link className="btn secondary" to="/security">Conta e segurança</Link>
          </div>
        </Card>
        <Card title="Parceiro P2P">
          <p className="muted">Entregue USDC e receba comissões em cada operação.</p>
          <Link className="btn secondary" to="/partner">Abrir painel do parceiro</Link>
        </Card>
      </div>
      <PhoneVerify />
    </>
  );
}
