import { useEffect, useState } from "react";
import { P2pApi } from "../api/p2p";
import { OrderView } from "../components/OrderView";
import { Alert, Badge, Card, Loading } from "../components/ui";
import { useLoad } from "../utils/hooks";
import { fmtUsdc } from "../utils/usdc";

export function ActivityPage() {
  const orders = useLoad(() => P2pApi.orders());
  const [open, setOpen] = useState<string | null>(null);
  const { reload } = orders;
  useEffect(() => {
    const t = setInterval(() => reload(), 8000);
    return () => clearInterval(t);
  }, [reload]);
  return (
    <>
      <h1>Atividade</h1>
      {orders.error && <Alert kind="error">{orders.error}</Alert>}
      {orders.loading && !orders.data ? <Loading /> : orders.data && orders.data.length === 0 ? (
        <p className="muted">Ainda sem operações.</p>
      ) : (
        <Card title="As suas operações">
          <ul className="list">
            {orders.data?.map((o) => (
              <li key={o.id}>
                <span>{o.type === "BUY_USDC" ? "Depósito" : "Levantamento"}<small>{o.reference}</small></span>
                <span>{fmtUsdc(o.usdc_amount)} <Badge status={o.status} />{" "}
                  <button className="ghost" onClick={() => setOpen(open === o.id ? null : o.id)}>{open === o.id ? "Fechar" : "Ver"}</button>
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {open && orders.data?.filter((o) => o.id === open).map((o) => (
        <OrderView key={o.id} order={o} role="user" onChange={() => reload()} />
      ))}
    </>
  );
}
