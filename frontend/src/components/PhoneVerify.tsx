import { useEffect, useState } from "react";
import { errorText } from "../api/client";
import { OnboardingApi, type OnboardingConfig } from "../api/onboarding";
import { useAuth } from "../auth/AuthContext";
import { Alert, Card } from "./ui";

/** Verificação do telefone por código. Só aparece se for exigida e o número ainda não estiver verificado. */
export function PhoneVerify({ onVerified }: { onVerified?: () => void }) {
  const { user, setUser } = useAuth();
  const [cfg, setCfg] = useState<OnboardingConfig | null>(null);
  const [sent, setSent] = useState(false);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { OnboardingApi.config().then(setCfg).catch(() => undefined); }, []);
  if (!user || !cfg || user.phone_verified || !cfg.p2p_require_phone || cfg.phone_verification_mode === "off") return null;

  async function request() {
    setBusy(true); setErr(null);
    try { await OnboardingApi.phoneRequest(); setSent(true); } catch (e) { setErr(errorText(e)); } finally { setBusy(false); }
  }
  async function verify() {
    setBusy(true); setErr(null);
    try { const u = await OnboardingApi.phoneVerify(code); setUser(u); onVerified?.(); } catch (e) { setErr(errorText(e)); } finally { setBusy(false); }
  }
  return (
    <Card title="Verificar telefone">
      <p>Antes do primeiro depósito, confirme o número <strong>{user.phone}</strong>.</p>
      {cfg.phone_verification_mode === "demo" && (
        <Alert kind="info">Modo de demonstração: não é enviado SMS. Use o código fornecido pela equipa.</Alert>
      )}
      {err && <Alert kind="error">{err}</Alert>}
      {!sent ? (
        <button disabled={busy} onClick={() => void request()}>Enviar código</button>
      ) : (
        <div className="p2p-row">
          <div className="p2p-field">
            <label htmlFor="ph-code">Código de 6 dígitos</label>
            <input id="ph-code" inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} />
          </div>
          <button disabled={busy || code.length !== 6} onClick={() => void verify()}>Confirmar</button>
        </div>
      )}
    </Card>
  );
}
