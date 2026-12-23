import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { AuthApi } from "../api/endpoints";
import { OnboardingApi } from "../api/onboarding";
import { useAuth } from "../auth/AuthContext";
import { Alert, Input } from "../components/ui";
import { GoogleButton } from "../components/GoogleButton";
import { useAction } from "../utils/hooks";

export function LoginPage() {
  const { login, loginWithGoogle } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mfa, setMfa] = useState("");
  const [needMfa, setNeedMfa] = useState(false);
  const a = useAction();
  const goHome = () => nav((loc.state as { from?: string } | null)?.from ?? "/", { replace: true });

  async function submit(e: FormEvent) {
    e.preventDefault();
    a.reset();
    try {
      await a.run(async () => {
        try {
          await login(email, password, mfa);
        } catch (err) {
          if (err instanceof ApiError && err.code === "MFA_REQUIRED") { setNeedMfa(true); return; }
          throw err;
        }
        goHome();
      });
    } finally { setPassword(""); }
  }

  return (
    <form onSubmit={submit}>
      <h1>Entrar</h1>
      {a.error && <Alert kind="error">{a.error}</Alert>}
      {needMfa && <Alert kind="info">Introduza o código de 6 dígitos da sua aplicação de autenticação.</Alert>}
      <GoogleButton onCredential={(c) => { a.reset(); void a.run(async () => { await loginWithGoogle(c); goHome(); }); }} />
      <Input label="Email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required />
      <Input label="Palavra-passe" type="password" autoComplete="current-password" value={password}
        onChange={(e) => setPassword(e.target.value)} required />
      {needMfa && (
        <Input label="Código MFA" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} autoComplete="one-time-code"
          value={mfa} onChange={(e) => setMfa(e.target.value)} required />
      )}
      <button disabled={a.busy}>{a.busy ? "A entrar…" : "Entrar"}</button>
      <p className="links"><Link to="/forgot">Esqueci-me da palavra-passe</Link> · <Link to="/register">Criar conta</Link></p>
    </form>
  );
}

export function RegisterPage() {
  const { loginWithGoogle } = useAuth();
  const nav = useNavigate();
  const [params] = useSearchParams();
  const ref = params.get("ref") ?? "";
  const [f, setF] = useState({ email: "", password: "", confirm: "" });
  const [sent, setSent] = useState(false);
  const [mismatch, setMismatch] = useState(false);
  const a = useAction();
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (f.password !== f.confirm) { setMismatch(true); return; }
    setMismatch(false);
    const ok = await a.run(() => OnboardingApi.register({ email: f.email, password: f.password, ...(ref ? { ref } : {}) }));
    if (ok) setSent(true);
  }

  if (sent) {
    return (
      <div>
        <h1>Verifique o seu email</h1>
        <Alert kind="success">Se os dados forem válidos, enviámos um código de confirmação para {f.email}.</Alert>
        <Link className="btn" to="/verify-email">Introduzir código</Link>
      </div>
    );
  }
  return (
    <form onSubmit={submit}>
      <h1>Criar conta</h1>
      {a.error && <Alert kind="error">{a.error}</Alert>}
      {mismatch && <Alert kind="error">As palavras-passe não coincidem.</Alert>}
      <GoogleButton onCredential={(c) => { a.reset(); void a.run(async () => { await loginWithGoogle(c); nav("/", { replace: true }); }); }} />
      <Input label="Email" type="email" autoComplete="email" value={f.email} onChange={set("email")} required />
      <Input label="Palavra-passe" type="password" autoComplete="new-password" value={f.password} onChange={set("password")}
        hint="Mínimo 10 caracteres, com maiúscula, minúscula e dígito." minLength={10} required />
      <Input label="Confirmar palavra-passe" type="password" autoComplete="new-password" value={f.confirm}
        onChange={set("confirm")} required />
      <button disabled={a.busy}>{a.busy ? "A criar…" : "Criar conta"}</button>
      <p className="links">Já tem conta? <Link to="/login">Entrar</Link> · <Link to="/terms">Termos</Link></p>
    </form>
  );
}

export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const [token, setToken] = useState(params.get("token") ?? "");
  const a = useAction();
  return (
    <form onSubmit={(e) => { e.preventDefault(); void a.run(() => AuthApi.verifyEmail(token.trim()), "Email confirmado. Já pode entrar."); }}>
      <h1>Confirmar email</h1>
      {a.error && <Alert kind="error">{a.error}</Alert>}
      {a.done && <Alert kind="success">{a.done} <Link to="/login">Entrar</Link></Alert>}
      <Input label="Código recebido por email" value={token} onChange={(e) => setToken(e.target.value)} required />
      <button disabled={a.busy}>Confirmar</button>
    </form>
  );
}

export function ForgotPage() {
  const [email, setEmail] = useState("");
  const a = useAction();
  return (
    <form onSubmit={(e) => { e.preventDefault(); void a.run(() => AuthApi.forgot(email), "Se o email existir, enviámos instruções de recuperação."); }}>
      <h1>Recuperar palavra-passe</h1>
      {a.error && <Alert kind="error">{a.error}</Alert>}
      {a.done && <Alert kind="success">{a.done} <Link to="/reset">Já tenho o código</Link></Alert>}
      <Input label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
      <button disabled={a.busy}>Enviar</button>
      <p className="links"><Link to="/login">Voltar</Link></p>
    </form>
  );
}

export function ResetPage() {
  const [params] = useSearchParams();
  const [token, setToken] = useState(params.get("token") ?? "");
  const [pwd, setPwd] = useState("");
  const a = useAction();
  return (
    <form onSubmit={(e) => { e.preventDefault(); void a.run(() => AuthApi.reset(token.trim(), pwd), "Palavra-passe alterada."); setPwd(""); }}>
      <h1>Nova palavra-passe</h1>
      {a.error && <Alert kind="error">{a.error}</Alert>}
      {a.done && <Alert kind="success">{a.done} <Link to="/login">Entrar</Link></Alert>}
      <Input label="Código recebido por email" value={token} onChange={(e) => setToken(e.target.value)} required />
      <Input label="Nova palavra-passe" type="password" autoComplete="new-password" value={pwd}
        onChange={(e) => setPwd(e.target.value)} minLength={10} required />
      <button disabled={a.busy}>Alterar</button>
    </form>
  );
}
