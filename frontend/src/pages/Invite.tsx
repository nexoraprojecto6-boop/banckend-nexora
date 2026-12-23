import { useState } from "react";
import { api } from "../api/client";
import { Alert, Card, Loading } from "../components/ui";
import { useLoad } from "../utils/hooks";

interface Referral { code: string; invited: number }

export function InvitePage() {
  const ref = useLoad(() => api<Referral>("/account/referral"));
  const [copied, setCopied] = useState(false);
  const link = ref.data ? `${window.location.origin}/register?ref=${ref.data.code}` : "";

  async function copy() {
    try { await navigator.clipboard.writeText(link); setCopied(true); setTimeout(() => setCopied(false), 2000); } catch { /* sem permissão */ }
  }
  async function share() {
    if (navigator.share) { try { await navigator.share({ title: "VERTIL PAY", text: "Crie a sua conta na VERTIL PAY", url: link }); } catch { /* cancelado */ } }
    else void copy();
  }
  return (
    <>
      <h1>Convidar amigos</h1>
      {ref.error && <Alert kind="error">{ref.error}</Alert>}
      {ref.loading ? <Loading /> : ref.data && (
        <Card title="O seu link de convite">
          <p className="mono">{link}</p>
          <p>Código: <strong>{ref.data.code}</strong> · Convidados: <strong>{ref.data.invited}</strong></p>
          <div className="p2p-actions">
            <button onClick={() => void copy()}>{copied ? "Copiado!" : "Copiar link"}</button>
            <button className="ghost" onClick={() => void share()}>Partilhar</button>
          </div>
          <p className="muted">Quem criar conta por este link fica associado a si. As regras de recompensa serão anunciadas.</p>
        </Card>
      )}
    </>
  );
}
