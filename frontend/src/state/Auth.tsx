// Who is logged in. The role always comes from GET /auth/me, never from the
// URL or local storage (App flow §1). Nothing financial is cached here.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { api, ApiError } from "../api/client";
import type { Me } from "../api/types";
import { setLanguage } from "../i18n";

type AuthState = {
  me: Me | null;
  loading: boolean;
  error: unknown; // /auth/me could not be asked: we do not know who this is
  refresh: () => Promise<Me | null>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);

  const refresh = useCallback(async () => {
    try {
      const m = await api<Me>("/auth/me", { quiet401: true });
      setMe(m);
      setError(null);
      setLanguage(m.preferred_language);
      return m;
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        setMe(null);
        setError(null);
        return null;
      }
      setError(e); // before "loading" ends, or the guard would send a signed-in owner to the login page
      throw e;
    } finally {
      setLoading(false);
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await api<void>("/auth/logout", { method: "POST", quiet401: true });
    } finally {
      setMe(null);
    }
  }, []);

  useEffect(() => {
    refresh().catch(() => undefined);
  }, [refresh]);

  const value = useMemo(() => ({ me, loading, error, refresh, logout }), [me, loading, error, refresh, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}
