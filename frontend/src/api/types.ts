export type IdentityStatus =
  | "NOT_STARTED" | "PENDING" | "PROCESSING" | "VERIFIED" | "REJECTED" | "NEEDS_REVIEW" | "EXPIRED";

export interface User {
  id: string; email: string; full_name: string; phone: string | null; country: string; status: string;
  identity_status: IdentityStatus; email_verified: boolean; mfa_enabled: boolean; role: string;
  created_at: string; last_activity_at: string | null;
  onboarding_completed: boolean; phone_verified: boolean; local_currency: string; display_currency: string | null;
}
export interface TokenPair { access_token: string; refresh_token: string; token_type: string; expires_in: number }
export interface Wallet {
  id: string; currency: string; status: string; available_balance: string; reserved_balance: string; created_at: string;
}
export interface Deposit {
  id: string; wallet_id: string; amount: string; currency: string; status: string; reference: string;
  provider: string; instructions: Record<string, unknown>; expires_at: string; completed_at: string | null;
  created_at: string;
}
export interface Withdrawal {
  id: string; wallet_id: string; amount: string; currency: string; status: string; reference: string;
  destination_masked: string; rejection_reason: string | null; contested_at: string | null; created_at: string;
  completed_at: string | null;
}
export interface Payment {
  id: string; reference: string; amount: string; currency: string; status: string; description: string | null;
  created_at: string;
}
export interface Transaction {
  id: string; wallet_id: string; type: string; amount: string; currency: string; status: string; reference: string;
  description: string | null; created_at: string;
}
export interface Page<T> { items: T[]; total: number; page: number; page_size: number; pages: number }
export interface Identity {
  id: string; status: IdentityStatus; reason: string | null; submitted_at: string | null; decided_at: string | null;
  valid_until: string | null; uploaded: string[];
}
export interface SessionInfo {
  id: string; created_at: string; last_seen_at: string; ip_address: string | null; user_agent: string | null;
  current: boolean;
}
export interface MfaSetup { secret: string; otpauth_uri: string }
