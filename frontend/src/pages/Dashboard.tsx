import { Link } from "react-router-dom";
import { P2pApi } from "../api/p2p";
import { useAuth } from "../auth/AuthContext";
import { Alert, Badge, Card, Loading, label } from "../components/ui";
import { useLoad } from "../utils/hooks";
import { displayCurrencyOf, fmtLocal, fmtUsdc, TERMINAL } from "../utils/usdc";

export function Dashboard() {
  const { user } = useAuth();
  const display = displayCurrencyOf(user);
  const wallet = useLoad(() => P2pApi.wallet(display && display !== "USDC" ? display : undefined));
  const orders = useLoad(() => P2pApi.orders());
  const active = orders.data?.filter((o) => !TERMINAL.includes(o.status)).length ?? 0;
  return (
    <>
      <h1>Olá, {user?.full_name.split(" ")[0]}</h1>
      {user && user.identity_status !== "VERIFIED" && (
        <Alert kind="warn">
          A sua identidade ainda não está verificada ({label(user.identity_status)}). Depositar, levantar e ser parceiro
          exigem verificação. <Link to="/identity">Verificar agora</Link>
        </Alert>
      )}
      {wallet.error && <Alert kind="error">{wallet.error}</Alert>}
      {wallet.loading ? <Loading /> : wallet.data && (
        <div className="p2p-grid">
          <Card title="Saldo disponível">
            <div className="p2p-big">{fmtUsdc(wallet.data.available)}</div>
            {wallet.data.display && <p className="muted">≈ {fmtLocal(wallet.data.display.available, wallet.data.display.currency)}</p>}
            <p className="muted">Retido em operações: {fmtUsdc(wallet.data.reserved)}</p>
          </Card>
          <Card title="Operações em curso">
            <div className="p2p-big">{active}</div>
            <Link to="/activity">Ver atividade</Link>
          </Card>
        </div>
      )}
      <div className="actions">
        <Link className="btn" to="/deposit">Depositar</Link>
        <Link className="btn secondary" to="/withdrawals">Levantar</Link>
        <Link className="btn secondary" to="/exchange">Trocar</Link>
      </div>
      <Card title="Últimas operações" actions={<Link to="/activity">Ver todas</Link>}>
        {orders.error && <Alert kind="error">{orders.error}</Alert>}
        {orders.loading ? <Loading /> : orders.data && orders.data.length === 0 ? <p className="muted">Ainda sem operações.</p> : (
          <ul className="list">
            {orders.data?.slice(0, 5).map((o) => (
              <li key={o.id}>
                <span>{o.type === "BUY_USDC" ? "Depósito" : "Levantamento"}<small>{o.reference}</small></span>
                <span>{fmtUsdc(o.usdc_amount)} <Badge status={o.status} /></span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
