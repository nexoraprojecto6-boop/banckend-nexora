import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { AuthApi, UserApi } from "../api/endpoints";
import { OnboardingApi } from "../api/onboarding";
import { refreshSession, setSessionExpiredHandler, tokens } from "../api/client";
import type { User } from "../api/types";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string, mfaCode?: string) => Promise<void>;
  loginWithGoogle: (credential: string) => Promise<void>;
  logout: () => Promise<void>;
  reloadUser: () => Promise<void>;
  setUser: (u: User) => void;
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setSessionExpiredHandler(() => { tokens.clear(); setUser(null); });
    (async () => {  // restaura a sessão após refresh da página
      try {
        if (tokens.hasRefresh() && (await refreshSession())) setUser(await UserApi.me());
      } catch { tokens.clear(); } finally { setLoading(false); }
    })();
  }, []);

  const login = useCallback(async (email: string, password: string, mfaCode?: string) => {
    tokens.set(await AuthApi.login({ email, password, mfa_code: mfaCode || undefined }));
    setUser(await UserApi.me());
  }, []);

  const loginWithGoogle = useCallback(async (credential: string) => {
    tokens.set(await OnboardingApi.google(credential));
    setUser(await UserApi.me());
  }, []);

  const logout = useCallback(async () => {
    try { await AuthApi.logout(); } catch { /* sessão pode já ter expirado */ }
    tokens.clear();
    setUser(null);
  }, []);

  const reloadUser = useCallback(async () => { setUser(await UserApi.me()); }, []);

  const value = useMemo(() => ({ user, loading, login, loginWithGoogle, logout, reloadUser, setUser }),
    [user, loading, login, loginWithGoogle, logout, reloadUser]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth fora do AuthProvider");
  return v;
}
