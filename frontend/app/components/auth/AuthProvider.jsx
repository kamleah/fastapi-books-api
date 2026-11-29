"use client";

/**
 * AuthProvider: shares 'who is logged in' with the whole app via React Context.
 * Use it anywhere with:  const { authenticated, user, logout } = useAuth();
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { getSession, logout as logoutRequest } from "@/lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState({
    loading: true,
    authenticated: false,
    user: null,
  });

  const refresh = useCallback(async () => {
    try {
      const data = await getSession();
      const next = {
        loading: false,
        authenticated: Boolean(data.authenticated),
        user: data.user ?? null,
      };
      setSession(next);
      return data;
    } catch {
      setSession({ loading: false, authenticated: false, user: null });
      return { authenticated: false };
    }
  }, []);

  // Runs once after the first render: ask the server for the current session.
  useEffect(() => {
    refresh();
  }, [refresh]);

  const logout = useCallback(async () => {
    try {
      await logoutRequest();
    } finally {
      setSession({ loading: false, authenticated: false, user: null });
    }
  }, []);

  const value = useMemo(
    () => ({ ...session, refresh, logout }),
    [session, refresh, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used within AuthProvider");
  return value;
}
