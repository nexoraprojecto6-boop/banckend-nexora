import { Route, Routes } from "react-router-dom";
import "./p2p.css";
import { AuthOnly, ProtectedLayout, PublicLayout } from "./components/Layout";
import { ActivityPage } from "./pages/Activity";
import { Dashboard } from "./pages/Dashboard";
import { DepositPage } from "./pages/Deposit";
import { ExchangePage } from "./pages/Exchange";
import { IdentityPage } from "./pages/Identity";
import { InvitePage } from "./pages/Invite";
import { OnboardingPage } from "./pages/Onboarding";
import { PartnerPage } from "./pages/Partner";
import { PayPage } from "./pages/Pay";
import { ProfilePage } from "./pages/Profile";
import { ForgotPage, LoginPage, RegisterPage, ResetPage, VerifyEmailPage } from "./pages/PublicPages";
import { SecurityPage } from "./pages/Security";
import { SupportPage } from "./pages/Support";
import { TermsPage } from "./pages/Terms";
import { TransactionsPage } from "./pages/Transactions";
import { WalletsPage } from "./pages/Wallets";
import { WithdrawalsPage } from "./pages/Withdrawals";

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="/forgot" element={<ForgotPage />} />
        <Route path="/reset" element={<ResetPage />} />
      </Route>
      <Route path="/terms" element={<main className="center"><div className="auth-box"><TermsPage /></div></main>} />
      <Route element={<AuthOnly />}>
        <Route path="/onboarding" element={<OnboardingPage />} />
      </Route>
      <Route element={<ProtectedLayout />}>
        <Route index element={<Dashboard />} />
        <Route path="/wallets" element={<WalletsPage />} />
        <Route path="/deposit" element={<DepositPage />} />
        <Route path="/withdrawals" element={<WithdrawalsPage />} />
        <Route path="/exchange" element={<ExchangePage />} />
        <Route path="/activity" element={<ActivityPage />} />
        <Route path="/partner" element={<PartnerPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/support" element={<SupportPage />} />
        <Route path="/invite" element={<InvitePage />} />
        <Route path="/pay" element={<PayPage />} />
        <Route path="/transactions" element={<TransactionsPage />} />
        <Route path="/identity" element={<IdentityPage />} />
        <Route path="/security" element={<SecurityPage />} />
        <Route path="*" element={<p>Página não encontrada.</p>} />
      </Route>
    </Routes>
  );
}
