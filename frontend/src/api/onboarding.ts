import { api } from "./client";
import type { TokenPair, User } from "./types";

export interface Country { code: string; name: string; currency: string; dial: string }
export interface OnboardingConfig {
  google_client_id: string | null; phone_verification_mode: string; p2p_require_phone: boolean;
  terms_version: string; min_age: number; support_email: string | null; support_whatsapp: string | null;
}

export const OnboardingApi = {
  config: () => api<OnboardingConfig>("/onboarding/config", { auth: false }),
  countries: (all = false) => api<Country[]>("/onboarding/countries", { auth: false, query: all ? { all: 1 } : undefined }),
  register: (b: { email: string; password: string; ref?: string }) =>
    api<{ message: string }>("/onboarding/register", { method: "POST", body: b, auth: false }),
  google: (credential: string) => api<TokenPair>("/onboarding/google", { method: "POST", body: { credential }, auth: false }),
  setCountry: (country: string) => api<User>("/onboarding/country", { method: "POST", body: { country } }),
  profile: (b: { first_name: string; last_name: string; phone: string; birth_date: string; birth_country: string;
    accept_terms: boolean }) => api<User>("/onboarding/profile", { method: "POST", body: b }),
  setDisplay: (display_currency: string | null) =>
    api<User>("/onboarding/preferences", { method: "POST", body: { display_currency } }),
  phoneRequest: () => api<{ mode: string }>("/onboarding/phone/request", { method: "POST" }),
  phoneVerify: (code: string) => api<User>("/onboarding/phone/verify", { method: "POST", body: { code } }),
};
