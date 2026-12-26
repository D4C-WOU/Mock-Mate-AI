"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  useCallback,
  type ReactNode,
} from "react";
import apiFetch, { ApiError } from "@/lib/api";
import type { UserResponse } from "@/types/api";

interface AuthContextType {
  user: UserResponse | null;
  isAuthenticated: boolean;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshSession = useCallback(async () => {
    try {
      const currentUser = await apiFetch<UserResponse>("/api/v1/auth/me");
      setUser(currentUser);
    } catch (error) {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshSession();
  }, [refreshSession]);

  const login = useCallback(async (email: string, password: string) => {
    const data = await apiFetch<{ access_token: string; user: UserResponse }>(
      "/api/v1/auth/login",
      {
        method: "POST",
        body: JSON.stringify({ email, password }),
      }
    );
    setUser(data.user);
  }, []);

  const register = useCallback(
    async (fullName: string, email: string, password: string) => {
      const data = await apiFetch<{ access_token: string; user: UserResponse }>(
        "/api/v1/auth/register",
        {
          method: "POST",
          body: JSON.stringify({ full_name: fullName, email, password }),
        }
      );
      setUser(data.user);
    },
    []
  );

  const logout = useCallback(async () => {
    try {
      await apiFetch<{ message: string }>("/api/v1/auth/logout", {
        method: "POST",
      });
    } catch {
      // Ignore logout errors; always clear local state
    } finally {
      setUser(null);
    }
  }, []);

  const isAuthenticated = !!user;

  return (
    <AuthContext.Provider
      value={{ user, isAuthenticated, loading, login, register, logout, refreshSession }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}

export function useRequireAuth() {
  const { user, isAuthenticated, loading } = useAuth();
  if (loading) {
    return { user: null, isAuthenticated: false, loading: true };
  }
  return { user, isAuthenticated, loading: false };
}
