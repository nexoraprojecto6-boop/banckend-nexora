import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

const ITEMS: [string, string][] = [
  ["/support", "Suporte"], ["/invite", "Convidar amigos"], ["/partner", "Ser parceiro P2P"], ["/profile", "Definições da conta"],
];

/** Menu do perfil (canto superior): suporte, convidar, parceiro P2P, definições da conta e sair. */
export function ProfileMenu() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const nav = useNavigate();
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDown); document.removeEventListener("keydown", onKey); };
  }, [open]);
  if (!user) return null;
  const initials = user.full_name.split(" ").filter(Boolean).slice(0, 2).map((s) => s[0]?.toUpperCase()).join("") || "?";
  return (
    <div className="p2p-menu" ref={ref}>
      <button className="p2p-avatar" aria-haspopup="menu" aria-expanded={open} aria-label="Menu do perfil" onClick={() => setOpen(!open)}>{initials}</button>
      {open && (
        <div className="p2p-dropdown" role="menu">
          <div className="p2p-dropdown-head"><strong>{user.full_name}</strong><small>{user.email}</small></div>
          {ITEMS.map(([to, text]) => (
            <Link key={to} to={to} role="menuitem" onClick={() => setOpen(false)}>{text}</Link>
          ))}
          <button role="menuitem" className="ghost" onClick={() => { setOpen(false); void logout().then(() => nav("/login", { replace: true })); }}>Sair</button>
        </div>
      )}
    </div>
  );
}
