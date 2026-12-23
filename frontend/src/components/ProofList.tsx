import { useCallback, useEffect, useState } from "react";
import { errorText } from "../api/client";
import { P2pApi, type ProofInfo } from "../api/p2p";
import { Alert } from "./ui";

/** Comprovativos da ordem. As imagens vêm do servidor com o token de sessão e ficam só em memória. */
export function ProofList({ orderId, refreshKey }: { orderId: string; refreshKey: string }) {
  const [items, setItems] = useState<ProofInfo[]>([]);
  const [view, setView] = useState<{ id: string; url: string; pdf: boolean } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(async () => {
    try { setItems(await P2pApi.proofs(orderId)); } catch (e) { setErr(errorText(e)); }
  }, [orderId]);
  useEffect(() => { void load(); }, [load, refreshKey]);
  useEffect(() => () => { if (view) URL.revokeObjectURL(view.url); }, [view]);

  async function open(p: ProofInfo) {
    setErr(null);
    try {
      const blob = await P2pApi.proofBlob(p.id);
      setView({ id: p.id, url: URL.createObjectURL(blob), pdf: p.content_type === "application/pdf" });
    } catch (e) { setErr(errorText(e)); }
  }
  if (items.length === 0) return null;
  return (
    <>
      <strong>Comprovativos</strong>
      {err && <Alert kind="error">{err}</Alert>}
      <ul className="p2p-kv">
        {items.map((p) => (
          <li key={p.id}>
            <span>{p.uploader_role === "user" ? "Cliente" : "Parceiro"} · {new Date(p.created_at ?? "").toLocaleString("pt-PT")}</span>
            <button className="ghost" onClick={() => void open(p)}>Ver</button>
          </li>
        ))}
      </ul>
      {view && !view.pdf && <img className="p2p-proof" src={view.url} alt="Comprovativo" />}
      {view && view.pdf && <a href={view.url} target="_blank" rel="noreferrer">Abrir PDF</a>}
    </>
  );
}
