import { Route, Routes } from "react-router-dom";
import "./p2p.css";
import { ProtectedLayout } from "./components/Layout";
import { AlertsPage, AuditPage, ReconciliationPage } from "./pages/Monitoring";
import { IdentityPage } from "./pages/IdentityReview";
import { LoginPage } from "./pages/Login";
import { Overview } from "./pages/Overview";
import { PaymentsPage, WithdrawalsPage } from "./pages/Operations";
import { P2PDisputesPage } from "./pages/P2PDisputes";
import { P2PPartnersPage } from "./pages/P2PPartners";
import { P2PRatesPage } from "./pages/P2PRates";
import { P2PReconciliationPage } from "./pages/P2PReconciliation";
import { P2PTestModePage } from "./pages/P2PTestMode";
import { UsersPage } from "./pages/Users";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedLayout />}>
        <Route index element={<Overview />} />
        <Route path="/identity" element={<IdentityPage />} />
        <Route path="/withdrawals" element={<WithdrawalsPage />} />
        <Route path="/payments" element={<PaymentsPage />} />
        <Route path="/alerts" element={<AlertsPage />} />
        <Route path="/users" element={<UsersPage />} />
        <Route path="/p2p/partners" element={<P2PPartnersPage />} />
        <Route path="/p2p/disputes" element={<P2PDisputesPage />} />
        <Route path="/p2p/rates" element={<P2PRatesPage />} />
        <Route path="/p2p/reconciliation" element={<P2PReconciliationPage />} />
        <Route path="/p2p/test" element={<P2PTestModePage />} />
        <Route path="/audit" element={<AuditPage />} />
        <Route path="/reconciliation" element={<ReconciliationPage />} />
        <Route path="*" element={<p>Página não encontrada.</p>} />
      </Route>
    </Routes>
  );
}
