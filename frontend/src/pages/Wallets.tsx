import { P2pApi } from "../api/p2p";
import { useAuth } from "../auth/AuthContext";
import { Alert, Card, Loading } from "../components/ui";
import { useLoad } from "../utils/hooks";
import { displayCurrencyOf, fmtNum, fmtUsdc } from "../utils/usdc";

export function WalletsPage() {
  const { user } = useAuth();
  const display = displayCurrencyOf(user);
  const wallet = useLoad(() => P2pApi.wallet(display && display !== "USDC" ? display : undefined));
  const rates = useLoad(() => P2pApi.rates());
  return (
    <>
      <h1>Carteira</h1>
      <p className="muted">A VERTIL PAY opera numa única moeda interna: o USDC. As outras moedas servem só para depositar, levantar e consultar valores ao câmbio da app.</p>
      {wallet.error && <Alert kind="error">{wallet.error}</Alert>}
      {wallet.loading ? <Loading /> : wallet.data && (
        <Card title="USDC">
          <div className="p2p-big">{fmtUsdc(wallet.data.available)}</div>
          {wallet.data.display && <p className="muted">≈ {fmtNum(wallet.data.display.available)} {wallet.data.display.currency}</p>}
          <p className="muted">Retido em operações: {fmtUsdc(wallet.data.reserved)}</p>
          <p className="mono">ID da carteira: {wallet.data.wallet_id}</p>
        </Card>
      )}
      <Card title="Câmbio da app (por 1 USDC)">
        {rates.loading ? <Loading /> : rates.data && rates.data.rates.length === 0 ? <p className="muted">Ainda sem taxas definidas.</p> : (
          <table className="p2p-table">
            <thead><tr><th>Moeda</th><th>Taxa</th><th>Margem</th></tr></thead>
            <tbody>
              {rates.data?.rates.map((r) => (
                <tr key={r.currency}><td>{r.currency}</td><td>{fmtNum(r.per_usdc, 4)}</td><td>{fmtNum(r.spread_bps / 100)}%</td></tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}
