import { NavLink, Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "./ui";

// [rota, texto, só ADMIN?] — espelha ROLE_PERMISSIONS do backend (que é a autoridade).
const NAV: [string, string, boolean][] = [
  ["/", "Resumo", false], ["/identity", "Identidade", false], ["/withdrawals", "Levantamentos", false],
  ["/payments", "Pagamentos", false], ["/alerts", "Alertas de fraude", false], ["/users", "Utilizadores", false],
  ["/p2p/partners", "Parceiros P2P", false], ["/p2p/disputes", "Disputas P2P", false],
  ["/p2p/rates", "Câmbio e métodos", true], ["/p2p/reconciliation", "Reconciliação P2P", true],
  ["/p2p/test", "Modo de teste", true],
  ["/audit", "Auditoria", true], ["/reconciliation", "Reconciliação", true],
];

export function ProtectedLayout() {
  const { user, logout } = useAuth();
  const loc = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />;
  const isAdmin = user.role === "ADMIN";
  return (
    <div className="shell">
      <aside>
        <div className="brand">VERTIL <b>PAY</b><small>Administração</small></div>
        <nav>
          {NAV.filter(([, , adminOnly]) => !adminOnly || isAdmin).map(([to, text]) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? "active" : "")}>{text}</NavLink>
          ))}
        </nav>
        <div className="who">
          <span>{user.full_name}<small>{user.role}</small></span>
          <button className="ghost" onClick={() => void logout()}>Terminar sessão</button>
        </div>
      </aside>
      <main>
        {!user.mfa_enabled && <Alert kind="warn">A sua conta de staff não tem MFA ativo. Ative-o (aplicação Web, “Conta e segurança”) — é obrigatório antes de produção.</Alert>}
        <Outlet />
      </main>
    </div>
  );
}
