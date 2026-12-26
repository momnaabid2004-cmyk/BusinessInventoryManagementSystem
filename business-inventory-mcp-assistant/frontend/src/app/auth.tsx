import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "../services/api";
import { refreshSession, setSession, setSignedOutHandler, type Session } from "../services/http";

interface Auth {
  session: Session | null;
  ready: boolean;
  can: (permission: string) => boolean;
  signIn: (username: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
}

export const AuthContext = createContext<Auth | null>(null);
export const useAuth = () => useContext(AuthContext)!;

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setState] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);
  const update = (next: Session | null) => { setSession(next); setState(next); };

  useEffect(() => {
    setSignedOutHandler(() => update(null));
    refreshSession().then((s) => { setState(s); setReady(true); });
  }, []);

  const value: Auth = {
    session,
    ready,
    can: (permission) => session?.permissions.includes(permission) ?? false,
    signIn: async (username, password) => update(await api.login(username, password)),
    signOut: async () => {
      await api.logout().catch(() => {});
      sessionStorage.clear();
      update(null);
    },
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
