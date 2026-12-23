import { useEffect, useState } from "react";
import { P2pApi, type FxRate } from "../api/p2p";
import { useAuth } from "../auth/AuthContext";
import { currencySymbol, displayCurrencyOf, fmtNum } from "../utils/usdc";

/** Cotação da app no canto: 1 USDC = X na moeda do utilizador. */
export function RateChip() {
  const { user } = useAuth();
  const [rates, setRates] = useState<FxRate[]>([]);
  useEffect(() => {
    let alive = true;
    const load = () => P2pApi.rates().then((r) => { if (alive) setRates(r.rates); }).catch(() => undefined);
    void load();
    const t = setInterval(() => void load(), 5 * 60 * 1000);
    return () => { alive = false; clearInterval(t); };
  }, []);
  const cur = displayCurrencyOf(user);
  const r = rates.find((x) => x.currency === cur);
  if (!cur || cur === "USDC" || !r) return null;
  return (
    <div className="p2p-chip" title="Câmbio fixo da app">
      1 USDC = <strong>{fmtNum(r.per_usdc, Number(r.per_usdc) >= 100 ? 0 : 2)} {currencySymbol(cur)}</strong>
      <small>{cur}</small>
    </div>
  );
}
