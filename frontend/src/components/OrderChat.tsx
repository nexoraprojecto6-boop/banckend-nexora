import { useCallback, useEffect, useRef, useState } from "react";
import { errorText } from "../api/client";
import { P2pApi, type ChatMessage, type Role } from "../api/p2p";
import { Alert } from "./ui";

/** Conversa da ordem (atualiza a cada 4 s). Texto simples; fica guardada para a equipa em caso de disputa. */
export function OrderChat({ orderId, role, canWrite }: { orderId: string; role: Role; canWrite: boolean }) {
  const [msgs, setMsgs] = useState<ChatMessage[]>([]);
  const [text, setText] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const load = useCallback(async () => {
    try { setMsgs(await P2pApi.messages(orderId)); } catch (e) { setErr(errorText(e)); }
  }, [orderId]);
  useEffect(() => {
    void load();
    const t = setInterval(() => void load(), 4000);
    return () => clearInterval(t);
  }, [load]);
  useEffect(() => { endRef.current?.scrollIntoView({ block: "nearest" }); }, [msgs.length]);

  async function send() {
    const body = text.trim();
    if (!body) return;
    setBusy(true); setErr(null);
    try { await P2pApi.sendMessage(orderId, body); setText(""); await load(); } catch (e) { setErr(errorText(e)); } finally { setBusy(false); }
  }
  return (
    <div className="p2p-chat">
      <p className="p2p-note">Fale só aqui. Nunca partilhe palavras-passe nem códigos e nunca liberte USDC sem ter recebido o pagamento. A conversa fica guardada para a equipa.</p>
      <div className="p2p-chat-log">
        {msgs.length === 0 && <p className="muted">Ainda sem mensagens.</p>}
        {msgs.map((m) => (
          <div key={m.id} className={`p2p-msg${m.sender_role === role ? " mine" : ""}`}>
            <span>{m.body}</span>
            <small>{m.sender_role === "user" ? "Cliente" : "Parceiro"} · {new Date(m.created_at ?? "").toLocaleTimeString("pt-PT", { hour: "2-digit", minute: "2-digit" })}</small>
          </div>
        ))}
        <div ref={endRef} />
      </div>
      {err && <Alert kind="error">{err}</Alert>}
      {canWrite ? (
        <div className="p2p-row">
          <div className="p2p-field">
            <label htmlFor={`chat-${orderId}`}>Mensagem</label>
            <input id={`chat-${orderId}`} value={text} maxLength={1000} onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); void send(); } }} />
          </div>
          <button disabled={busy || !text.trim()} onClick={() => void send()}>Enviar</button>
        </div>
      ) : <p className="muted">A conversa desta ordem está fechada.</p>}
    </div>
  );
}
