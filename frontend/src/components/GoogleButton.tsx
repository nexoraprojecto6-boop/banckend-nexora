import { useEffect, useRef, useState } from "react";
import { OnboardingApi } from "../api/onboarding";

interface GoogleId {
  initialize: (o: { client_id: string; callback: (r: { credential: string }) => void }) => void;
  renderButton: (el: HTMLElement, o: Record<string, unknown>) => void;
}
declare global { interface Window { google?: { accounts: { id: GoogleId } } } }

const SRC = "https://accounts.google.com/gsi/client";

/** Botão "Continuar com Google". O ID de cliente vem do backend (variável GOOGLE_CLIENT_ID no Render). */
export function GoogleButton({ onCredential, onError }: { onCredential: (credential: string) => void; onError?: (m: string) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const cb = useRef({ onCredential, onError });
  cb.current = { onCredential, onError };
  const [clientId, setClientId] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    OnboardingApi.config().then((c) => { if (alive) setClientId(c.google_client_id); }).catch(() => undefined);
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    if (!clientId || !ref.current) return;
    const el = ref.current;
    const start = () => {
      if (!window.google) { cb.current.onError?.("Não foi possível carregar o Google."); return; }
      window.google.accounts.id.initialize({ client_id: clientId, callback: (r) => cb.current.onCredential(r.credential) });
      window.google.accounts.id.renderButton(el, { theme: "outline", size: "large", text: "continue_with", width: 280 });
    };
    if (window.google) { start(); return; }
    const s = document.createElement("script");
    s.src = SRC; s.async = true; s.defer = true; s.onload = start;
    s.onerror = () => cb.current.onError?.("Não foi possível carregar o Google.");
    document.head.appendChild(s);
  }, [clientId]);

  if (!clientId) return null;
  return <div className="p2p-google" ref={ref} />;
}
