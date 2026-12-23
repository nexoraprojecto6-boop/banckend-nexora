import { OnboardingApi } from "../api/onboarding";
import { Card, Loading } from "../components/ui";
import { useLoad } from "../utils/hooks";

export function SupportPage() {
  const cfg = useLoad(() => OnboardingApi.config());
  return (
    <>
      <h1>Suporte</h1>
      {cfg.loading ? <Loading /> : (
        <Card title="Fale connosco">
          {cfg.data?.support_email && <p>Email: <a href={`mailto:${cfg.data.support_email}`}>{cfg.data.support_email}</a></p>}
          {cfg.data?.support_whatsapp && <p>WhatsApp: <a href={`https://wa.me/${cfg.data.support_whatsapp}`} target="_blank" rel="noreferrer">+{cfg.data.support_whatsapp}</a></p>}
          {!cfg.data?.support_email && !cfg.data?.support_whatsapp && <p className="muted">Os contactos de suporte ainda não foram configurados.</p>}
        </Card>
      )}
      <Card title="Dúvidas frequentes">
        <ul className="p2p-kv">
          <li><span><strong>O parceiro não confirma o meu pagamento.</strong><br />Envie o comprovativo (obrigatório ao tocar em “Já paguei”). Se o parceiro não confirmar a tempo, a ordem passa a disputa automática, o saldo dele é congelado e a equipa decide.</span></li>
          <li><span><strong>Paguei, mas escolhi o método errado.</strong><br />Abra uma disputa na ordem e explique na conversa. Nunca confirme um pagamento que não recebeu.</span></li>
          <li><span><strong>Quanto tempo demora?</strong><br />Depende de haver parceiros online para o seu método. Se ninguém aceitar a tempo, o pedido expira sem custos.</span></li>
        </ul>
      </Card>
    </>
  );
}
