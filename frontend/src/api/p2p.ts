import { api, apiBlob } from "./client";

export type OrderType = "BUY_USDC" | "SELL_USDC";
export type Role = "user" | "partner";

export interface P2PWallet {
  wallet_id: string; currency: string; available: string; reserved: string;
  display?: { currency: string; available: string; reserved: string };
}
export interface FxRate { currency: string; per_usdc: string; spread_bps: number }
export type Category = "BANK" | "MOBILE_WALLET" | "EWALLET" | "CRYPTO";
export interface Method {
  id: string; code: string; name: string; country: string; currency: string; category: Category; network: string | null;
}
export interface Order {
  id: string; reference: string; type: OrderType; status: string; usdc_amount: string; currency: string;
  local_amount: string; rate: string; fee_usdc: string; method_id: string; partner_assigned: boolean;
  proof_reference: string | null; cancel_reason: string | null; expires_at: string | null;
  pay_deadline_at: string | null; created_at: string | null; completed_at: string | null;
  payment_details?: Record<string, unknown> | null; payer_details?: Record<string, unknown> | null;
  partners_notified?: number; role?: Role;
}
export interface PartnerProfile {
  id: string; user_id: string; status: string; online: boolean; per_order_max_usdc: string;
  daily_limit_usdc: string; reason: string | null; last_seen_at: string | null;
  frozen_at: string | null; frozen_amount: string; freeze_reason: string | null;
}
export interface ProofInfo {
  id: string; filename: string; content_type: string; size: number; uploader_role: Role; created_at: string | null;
}
export interface ChatMessage { id: string; sender_role: Role; body: string; created_at: string | null }
export interface PartnerMe {
  partner: PartnerProfile | null; min_balance_usdc: string;
  methods?: { method_id: string; min_local: string; max_local: string; active: boolean }[];
}

export const P2pApi = {
  wallet: (display?: string) => api<P2PWallet>("/p2p/wallet", { query: { display } }),
  rates: () => api<{ base: string; rates: FxRate[] }>("/p2p/fx/rates"),
  convert: (amount: string, source: string, target: string) =>
    api<{ result: string }>("/p2p/fx/convert", { query: { amount, source, target } }),
  methods: (country?: string) => api<Method[]>("/p2p/payment-methods", { query: { country } }),

  createOrder: (b: { type: OrderType; usdc_amount: string; currency: string; method_id: string;
    receive_details?: Record<string, string>; payer_details?: Record<string, string> }, key: string) =>
    api<Order>("/p2p/orders", { method: "POST", body: b, idempotencyKey: key }),
  orders: () => api<Order[]>("/p2p/orders"),
  order: (id: string) => api<Order>(`/p2p/orders/${id}`),
  paid: (id: string, proof?: string) =>
    api<Order>(`/p2p/orders/${id}/paid`, { method: "POST", body: { proof_reference: proof || null } }),
  confirm: (id: string) => api<Order>(`/p2p/orders/${id}/confirm`, { method: "POST" }),
  cancel: (id: string) => api<Order>(`/p2p/orders/${id}/cancel`, { method: "POST" }),
  dispute: (id: string, reason: string) =>
    api<{ id: string }>(`/p2p/orders/${id}/dispute`, { method: "POST", body: { reason } }),

  uploadProof: (id: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return api<ProofInfo>(`/p2p/orders/${id}/proof`, { method: "POST", form });
  },
  proofs: (id: string) => api<ProofInfo[]>(`/p2p/orders/${id}/proofs`),
  proofBlob: (proofId: string) => apiBlob(`/p2p/proofs/${proofId}`),
  messages: (id: string) => api<ChatMessage[]>(`/p2p/orders/${id}/messages`),
  sendMessage: (id: string, body: string) =>
    api<ChatMessage>(`/p2p/orders/${id}/messages`, { method: "POST", body: { body } }),

  partnerMe: () => api<PartnerMe>("/p2p/partner/me"),
  partnerApply: () => api<PartnerProfile>("/p2p/partner/apply", { method: "POST" }),
  partnerOnline: (online: boolean) => api<PartnerProfile>("/p2p/partner/online", { method: "POST", body: { online } }),
  partnerHeartbeat: () => api<unknown>("/p2p/partner/heartbeat", { method: "POST" }),
  partnerAddMethod: (b: { method_id: string; details: Record<string, string>; min_local: string; max_local: string }) =>
    api<{ id: string }>("/p2p/partner/methods", { method: "POST", body: b }),
  partnerRequests: () => api<Order[]>("/p2p/partner/requests"),
  partnerOrders: () => api<Order[]>("/p2p/partner/orders"),
  partnerAccept: (id: string) => api<Order>(`/p2p/partner/orders/${id}/accept`, { method: "POST" }),
};
