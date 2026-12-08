// Contexto de autenticação do frontend Sentinel QA.
//
// Responsabilidades
// -----------------
// - Manter o usuário autenticado e o estado de carregamento.
// - Expor `login` e `logout` para os componentes.
// - Entregar os tokens ao cliente HTTP (que os guarda em memória).
//
// Os tokens **não** são persistidos: ficam em memória no módulo `api.ts`.
// Após um reload da página, a sessão termina e o usuário precisa entrar
// novamente. Esse é o comportamento aceito no MVP — a migração para cookie
// httpOnly + CSRF (FE-02 completo) elimina a necessidade de manter o token
// acessível ao JavaScript.

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import {
  api,
  clearTokens,
  getMe,
  getRefreshToken,
  login as apiLogin,
  logout as apiLogout,
  UserResponse,
} from "./api";

type AuthContextValue = {
  user: UserResponse | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserResponse | null>(null);
  const [loading, setLoading] = useState(true);

  // Ao montar, tenta restaurar a sessão. Só é possível se ainda houver
  // tokens em memória — o que, na prática, não ocorre após um reload, já que
  // nada é persistido. O efeito existe para tratar a navegação dentro da
  // própria SPA, em que o contexto pode ser remontado.
  useEffect(() => {
    let cancelled = false;

    async function restoreSession() {
      if (!getRefreshToken()) {
        if (!cancelled) {
          setLoading(false);
        }
        return;
      }

      try {
        const me = await getMe();
        if (!cancelled) {
          setUser(me);
        }
      } catch {
        // Falhou: sem sessão válida.
        clearTokens();
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void restoreSession();

    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    // `apiLogin` já guarda os tokens em memória.
    await apiLogin(email, password);
    const me = await getMe();
    setUser(me);
  }, []);

  const logout = useCallback(async () => {
    const refresh = getRefreshToken();
    if (refresh) {
      try {
        await apiLogout(refresh);
      } catch {
        // O logout é idempotente no backend: uma falha de rede não deve
        // impedir o encerramento da sessão no cliente.
      }
    }
    clearTokens();
    setUser(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ user, loading, login, logout }),
    [user, loading, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/** Acesso ao contexto de autenticação. */
export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth precisa estar dentro de um AuthProvider");
  }
  return context;
}

// Reexporta a instância do cliente para quem precisar do objeto bruto.
export { api };
