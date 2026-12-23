import { api, apiBlob } from "./client";
import type { AdminIdentity, AdminPayment, AdminWithdrawal, AuditLog, FraudAlert, Page, Reconciliation, Role, TokenPair,
  User } from "./types";

type Q = Record<string, string | number | undefined>;

export const Auth = {
  login: (email: string, password: string, mfa_code?: string) =>
    api<TokenPair>("/auth/login", { method: "POST", auth: false, body: { email, password, ...(mfa_code ? { mfa_code } : {}) } }),
  logout: () => api<unknown>("/auth/logout", { method: "POST" }),
  me: () => api<User>("/users/me"),
};

export const Admin = {
  users: (q: Q) => api<Page<User>>("/admin/users", { query: q }),
  setStatus: (id: string, status: string, reason: string) =>
    api<User>(`/admin/users/${id}/status`, { method: "PATCH", body: { status, reason } }),
  setRole: (id: string, role: Role) => api<User>(`/admin/users/${id}/role`, { method: "PATCH", body: { role } }),

  identityPending: () => api<AdminIdentity[]>("/admin/identity/pending"),
  reviewIdentity: (id: string, decision: "APPROVED" | "REJECTED", reason: string) =>
    api<AdminIdentity>(`/admin/identity/${id}/review`, { method: "POST", body: { decision, reason } }),
  artifact: (vid: string, aid: string) => apiBlob(`/admin/identity/${vid}/artifacts/${aid}`),

  withdrawals: (q: Q) => api<Page<AdminWithdrawal>>("/admin/withdrawals", { query: q }),
  approveWithdrawal: (id: string) => api<unknown>(`/admin/withdrawals/${id}/approve`, { method: "POST" }),
  rejectWithdrawal: (id: string, reason: string) => api<unknown>(`/admin/withdrawals/${id}/reject`, { method: "POST", body: { reason } }),

  payments: (q: Q) => api<Page<AdminPayment>>("/admin/payments", { query: q }),
  approvePayment: (id: string) => api<unknown>(`/admin/payments/${id}/approve`, { method: "POST" }),
  rejectPayment: (id: string, reason: string) => api<unknown>(`/admin/payments/${id}/reject`, { method: "POST", body: { reason } }),
  reversePayment: (id: string, reason: string) => api<unknown>(`/admin/payments/${id}/reverse`, { method: "POST", body: { reason } }),

  alerts: (q: Q) => api<Page<FraudAlert>>("/admin/fraud-alerts", { query: q }),
  resolveAlert: (id: string, note: string) => api<FraudAlert>(`/admin/fraud-alerts/${id}/resolve`, { method: "POST", body: { note } }),

  audit: (q: Q) => api<Page<AuditLog>>("/admin/audit-logs", { query: q }),
  reconcile: () => api<Reconciliation>("/admin/reconciliation/run", { method: "POST" }),
};

// ---- P2P / câmbio (USDC) ----
export interface P2PRate { currency: string; per_usdc: string; spread_bps: number }
export interface P2PMethod {
  id: string; code: string; name: string; country: string; currency: string; category: string; network: string | null;
}
export interface P2PPartner {
  id: string; user_id: string; email: string | null; full_name: string | null; status: string; online: boolean;
  per_order_max_usdc: string; daily_limit_usdc: string; reason: string | null; last_seen_at: string | null;
  frozen_at: string | null; frozen_amount: string; freeze_reason: string | null;
}
export interface P2PMessage { id: string; sender_role: "user" | "partner"; body: string; created_at: string | null }
export interface P2PProofInfo { id: string; filename: string; content_type: string; size: number; uploader_role: string; created_at: string | null }
export interface ReconIssue { kind: string; [k: string]: unknown }
export interface ReconResult { ok: boolean; checked: Record<string, number>; discrepancies: ReconIssue[] }
export interface TestMode { enabled: boolean; environment: string; max_credit_usdc: string; user_cap_usdc: string }
export interface Diagnostics { ok: boolean; missing_constants: string[]; environment: string; test_features: boolean; phone_verification_mode: string }
export interface P2POrderLite {
  id: string; reference: string; type: string; status: string; usdc_amount: string; currency: string;
  local_amount: string; created_at: string | null;
}
export interface P2PDispute {
  id: string; order_id: string; reason: string; status: string; created_at: string | null; order: P2POrderLite | null;
  auto: boolean;
}

export const P2P = {
  rates: () => api<{ base: string; rates: P2PRate[] }>("/p2p/fx/rates"),
  setRate: (currency: string, rate: string, spread_bps: number) =>
    api<P2PRate>(`/p2p/admin/fx/rates/${currency.toUpperCase()}`, { method: "POST", body: { rate, spread_bps, active: true } }),
  methods: () => api<P2PMethod[]>("/p2p/payment-methods"),
  createMethod: (b: { code: string; name: string; country: string; currency: string; category: string; network?: string }) =>
    api<{ id: string }>("/p2p/admin/payment-methods", { method: "POST", body: b }),
  seedCatalog: () => api<{ created: number; skipped: number }>("/p2p/admin/catalog/seed", { method: "POST" }),
  partners: (status?: string) => api<P2PPartner[]>("/p2p/admin/partners", { query: { status } }),
  approve: (id: string, per_order_max_usdc?: string, daily_limit_usdc?: string) =>
    api<P2PPartner>(`/p2p/admin/partners/${id}/approve`, { method: "POST", body: { per_order_max_usdc: per_order_max_usdc || null, daily_limit_usdc: daily_limit_usdc || null } }),
  reject: (id: string, reason: string) => api<P2PPartner>(`/p2p/admin/partners/${id}/reject`, { method: "POST", body: { reason } }),
  suspend: (id: string, reason: string) => api<P2PPartner>(`/p2p/admin/partners/${id}/suspend`, { method: "POST", body: { reason } }),
  disputes: () => api<P2PDispute[]>("/p2p/admin/disputes"),
  resolve: (id: string, resolution: "RELEASE" | "REFUND", note: string) =>
    api<unknown>(`/p2p/admin/disputes/${id}/resolve`, { method: "POST", body: { resolution, note: note || null } }),
  unfreeze: (id: string, reason: string) =>
    api<P2PPartner>(`/p2p/admin/partners/${id}/unfreeze`, { method: "POST", body: { reason } }),
  messages: (orderId: string) => api<P2PMessage[]>(`/p2p/admin/orders/${orderId}/messages`),
  proofs: (orderId: string) => api<P2PProofInfo[]>(`/p2p/admin/orders/${orderId}/proofs`),
  proofBlob: (proofId: string) => apiBlob(`/p2p/admin/proofs/${proofId}`),
  reconcile: () => api<ReconResult>("/p2p/admin/reconciliation/run", { method: "POST" }),
  releaseOrphan: (wallet_id: string, amount: string, reason: string) =>
    api<{ released: string }>("/p2p/admin/reconciliation/release-orphan", { method: "POST", body: { wallet_id, amount, reason } }),
  testMode: () => api<TestMode>("/p2p/admin/test-mode"),
  testCredit: (email: string, amount: string) =>
    api<{ email: string; credited: string }>("/p2p/admin/test-credit", { method: "POST", body: { email, amount } }),
  diagnostics: () => api<Diagnostics>("/p2p/admin/diagnostics"),
  expire: () => api<{ expired: number }>("/p2p/admin/expire", { method: "POST" }),
};
