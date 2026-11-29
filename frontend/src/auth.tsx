import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, setUnauthorizedHandler } from "./api";
import type { Org, Session, User } from "./types";

interface AuthState {
  user: User | null;
  org: Org | null;
  isAdmin: boolean;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (data: { org_name: string; name: string; email: string; password: string }) => Promise<void>;
  logout: () => Promise<void>;
  logoutEverywhere: () => Promise<void>;
  changePassword: (current_password: string, new_password: string) => Promise<void>;
  setOrg: (org: Org) => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [org, setOrg] = useState<Org | null>(null);
  const [loading, setLoading] = useState(true);

  const clear = useCallback(() => {
    setUser(null);
    setOrg(null);
  }, []);

  const start = useCallback((s: Session) => {
    setUser(s.user);
    setOrg(s.org);
  }, []);

  useEffect(() => {
    localStorage.removeItem("prazocerto.token"); // resto da versão 0.1, que guardava o token aqui
    setUnauthorizedHandler(clear);
    // o cookie (se existir) vai junto automaticamente; o servidor diz se a sessão é válida
    api.get<Session>("/api/auth/me").then(start).catch(clear).finally(() => setLoading(false));
  }, [clear, start]);

  const value: AuthState = {
    user, org, loading, setOrg,
    isAdmin: user?.role === "admin",
    login: async (email, password) => start(await api.send<Session>("POST", "/api/auth/login", { email, password })),
    register: async (data) => start(await api.send<Session>("POST", "/api/auth/register", data)),
    logout: async () => { await api.send("POST", "/api/auth/logout").catch(() => {}); clear(); },
    logoutEverywhere: async () => { await api.send("POST", "/api/auth/logout-all"); clear(); },
    changePassword: async (current_password, new_password) =>
      start(await api.send<Session>("PUT", "/api/auth/password", { current_password, new_password })),
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth fora do AuthProvider");
  return ctx;
}
