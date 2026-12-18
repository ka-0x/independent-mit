import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, loadTokens, request, setTokens } from "../services/api";

type AuthState = {
  user: any | null;
  profile: any | null;
  loading: boolean;
  isAdmin: boolean;
  isStaff: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (payload: Record<string, string>) => Promise<void>;
  logout: () => void;
  refresh: () => Promise<void>;
  setTheme: (theme: "light" | "dark") => Promise<void>;
  theme: "light" | "dark";
};

const AuthContext = createContext<AuthState | null>(null);

const STAFF_ROLES = ["administrator", "professor", "teaching_assistant", "grader", "laboratory_instructor"];
const ADMIN_ROLES = ["administrator"];

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<any | null>(null);
  const [profile, setProfile] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [theme, setThemeState] = useState<"light" | "dark">(() => (localStorage.getItem("imit_theme") as "light" | "dark") || "light");

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  const refresh = useCallback(async () => {
    try {
      const data = await api.get("/auth/me/");
      setUser(data.user);
      setProfile(data.profile);
      if (data.profile?.theme && data.profile.theme !== theme) {
        setThemeState(data.profile.theme);
        localStorage.setItem("imit_theme", data.profile.theme);
      }
    } catch {
      setUser(null);
      setProfile(null);
    }
  }, [theme]);

  useEffect(() => {
    (async () => {
      if (loadTokens()?.access) await refresh();
      setLoading(false);
    })();
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const data = await request("POST", "/auth/login/", { username, password }, { retry: false });
    setTokens({ access: data.access, refresh: data.refresh });
    setUser(data.user);
    const me = await api.get("/auth/me/");
    setProfile(me.profile);
  }, []);

  const register = useCallback(async (payload: Record<string, string>) => {
    const data = await request("POST", "/auth/register/", payload, { retry: false });
    setTokens({ access: data.access, refresh: data.refresh });
    setUser(data.user);
    const me = await api.get("/auth/me/");
    setProfile(me.profile);
  }, []);

  const logout = useCallback(() => {
    setTokens(null);
    setUser(null);
    setProfile(null);
  }, []);

  const setTheme = useCallback(async (next: "light" | "dark") => {
    setThemeState(next);
    localStorage.setItem("imit_theme", next);
    try {
      await api.patch("/profile/me/", { theme: next });
    } catch {
      /* theme still applies locally */
    }
  }, []);

  const value = useMemo<AuthState>(() => {
    const roles: string[] = user?.roles || [];
    return {
      user, profile, loading,
      isAdmin: user?.is_superuser || roles.some((r) => ADMIN_ROLES.includes(r)),
      isStaff: user?.is_superuser || roles.some((r) => STAFF_ROLES.includes(r)),
      login, register, logout, refresh, setTheme, theme,
    };
  }, [user, profile, loading, theme, login, register, logout, refresh, setTheme]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
