"use client";

import * as React from "react";

import {
  ApiError,
  authLogin,
  authLogout,
  authMe,
  authRegister,
} from "@/lib/api";
import type { UserPublic } from "@/lib/types";

interface AuthContextValue {
  user: UserPublic | null;
  loading: boolean;
  refresh: () => Promise<void>;
  login: (email: string, password: string) => Promise<UserPublic>;
  register: (email: string, password: string) => Promise<UserPublic>;
  logout: () => Promise<void>;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = React.useState<UserPublic | null>(null);
  const [loading, setLoading] = React.useState<boolean>(true);

  const refresh = React.useCallback(async () => {
    try {
      const me = await authMe();
      setUser(me);
    } catch (e) {
      if (e instanceof ApiError) {
        // 401 (not logged in) and 503 (auth off / Mongo down) both -> no user.
        setUser(null);
      } else {
        // Network error etc. - keep whatever user we had, but stop loading.
        // eslint-disable-next-line no-console
        console.warn("auth refresh failed:", e);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  const login = React.useCallback(async (email: string, password: string) => {
    const result = await authLogin(email, password);
    setUser(result.user);
    return result.user;
  }, []);

  const register = React.useCallback(
    async (email: string, password: string) => {
      // Register returns the created user but does NOT set cookies.
      // Immediately follow with login to obtain a session.
      await authRegister(email, password);
      const result = await authLogin(email, password);
      setUser(result.user);
      return result.user;
    },
    [],
  );

  const logout = React.useCallback(async () => {
    try {
      await authLogout();
    } catch {
      // Clearing local state is correct whether or not the server call succeeds.
    }
    setUser(null);
  }, []);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  const value = React.useMemo<AuthContextValue>(
    () => ({ user, loading, refresh, login, register, logout }),
    [user, loading, refresh, login, register, logout],
  );

  return (
    <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within <AuthProvider>.");
  }
  return ctx;
}