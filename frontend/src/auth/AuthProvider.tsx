import { useCallback, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import {
  authApi,
  refreshAccessToken,
  setAccessToken,
  setSessionExpiredHandler,
} from "../api";
import type { User } from "../types";
import { AuthContext } from "./auth-context";
import { hasRefreshSession } from "./session";

export default function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    const restoreSession = async () => {
      if (!hasRefreshSession()) {
        if (!cancelled) {
          setLoading(false);
        }
        return;
      }

      try {
        const accessToken = await refreshAccessToken();
        if (cancelled) return;

        setToken(accessToken);
        const response = await authApi.getMe();
        if (!cancelled) {
          setUser(response.data.user);
        }
      } catch {
        if (!cancelled) {
          setAccessToken(null);
          setToken(null);
          setUser(null);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    void restoreSession();

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    setSessionExpiredHandler(() => {
      setToken(null);
      setUser(null);
    });

    return () => setSessionExpiredHandler(null);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const response = await authApi.login(email, password);
    setAccessToken(response.data.access_token);
    setToken(response.data.access_token);
    setUser(response.data.user);
    setLoading(false);
  }, []);

  const logout = useCallback(async () => {
    setAccessToken(null);
    setToken(null);
    setUser(null);

    try {
      await authApi.logout();
    } catch {
      // The local session is already gone if the server cannot be reached.
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const response = await authApi.getMe();
    setUser(response.data.user);
  }, []);

  const value = useMemo(
    () => ({ user, token, loading, login, logout, refreshUser }),
    [user, token, loading, login, logout, refreshUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
