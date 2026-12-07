// Cliente HTTP da API Sentinel QA.
//
// Escopo desta camada (FE-01/FE-02 mínimo)
// ----------------------------------------
// Autenticação: login, renovação silenciosa do access token e logout.
// Recursos: perfil do usuário autenticado e lista de projetos.
//
// Os tokens vivem **apenas em memória** (variáveis de módulo), nunca em
// localStorage: um XSS não consegue ler o que não foi persistido. O efeito
// colateral aceito no MVP é que um reload da página encerra a sessão — a
// migração para cookie httpOnly + CSRF (FE-02 completo) resolve isso sem
// expor o token ao JavaScript.
//
// A renovação usa o refresh token no corpo da requisição, e não em cookie:
// é a decisão de escopo registrada para esta tarefa.

import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";

// --- Tipos -------------------------------------------------------------------

export type TokenResponse = {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
};

export type UserResponse = {
  id: string;
  email: string;
  name: string;
  role: string;
  is_active: boolean;
  created_at: string;
};

export type ProjectResponse = {
  id: string;
  name: string;
  description: string | null;
  owner_id: string;
  created_at: string;
  updated_at: string;
};

/** Configuração de uma requisição que pode ser repetida após renovação. */
type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean };

// --- Configuração do cliente -------------------------------------------------

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api";

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { "Content-Type": "application/json" },
});

// --- Estado da sessão (em memória) -------------------------------------------

let accessToken: string | null = null;
let refreshToken: string | null = null;

export function setTokens(access: string, refresh: string): void {
  accessToken = access;
  refreshToken = refresh;
}

export function clearTokens(): void {
  accessToken = null;
  refreshToken = null;
}

export function getAccessToken(): string | null {
  return accessToken;
}

export function getRefreshToken(): string | null {
  return refreshToken;
}

// --- Interceptors ------------------------------------------------------------

api.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.set("Authorization", `Bearer ${accessToken}`);
  }
  return config;
});

/**
 * Promessa de renovação em andamento, compartilhada entre requisições.
 *
 * O backend detecta **reuso** de refresh token e revoga toda a família da
 * sessão. Duas respostas 401 simultâneas que disparassem duas renovações
 * paralelas com o mesmo token fariam a segunda ser tratada como reuso —
 * derrubando a sessão do usuário sem motivo. Com a promessa compartilhada,
 * as duas requisições aguardam a **mesma** renovação.
 */
let refreshInFlight: Promise<string | null> | null = null;

/**
 * Renova o access token usando o refresh token guardado.
 *
 * @returns O novo access token, ou `null` se a renovação não foi possível.
 */
async function renewAccessToken(): Promise<string | null> {
  if (!refreshToken) {
    return null;
  }
  if (refreshInFlight) {
    return refreshInFlight;
  }

  const currentRefreshToken = refreshToken;

  refreshInFlight = (async () => {
    try {
      // Usa o axios global, e não a instância `api`: a renovação não deve
      // passar pelo interceptor de resposta que a disparou.
      const response = await axios.post<TokenResponse>(
        `${API_BASE_URL}/auth/refresh`,
        { refresh_token: currentRefreshToken },
        { headers: { "Content-Type": "application/json" } },
      );
      setTokens(response.data.access_token, response.data.refresh_token);
      return response.data.access_token;
    } catch {
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();

  return refreshInFlight;
}

/** Encerra a sessão local e leva o usuário para a tela de login. */
function endSession(): void {
  clearTokens();
  window.location.assign("/login");
}

/** `true` quando a requisição é de login/refresh: não faz sentido renová-la. */
function isSessionEndpoint(url: string): boolean {
  return url.includes("/auth/login") || url.includes("/auth/refresh");
}

api.interceptors.response.use(
  (response) => response,
  async (error: unknown) => {
    if (!axios.isAxiosError(error)) {
      return Promise.reject(error);
    }

    const axiosError = error as AxiosError;
    const original = axiosError.config as RetriableConfig | undefined;

    // Só um 401 de uma requisição autenticada justifica renovação.
    if (axiosError.response?.status !== 401 || !original) {
      return Promise.reject(error);
    }
    if (original._retried) {
      return Promise.reject(error);
    }
    if (isSessionEndpoint(original.url ?? "")) {
      return Promise.reject(error);
    }
    if (!refreshToken) {
      return Promise.reject(error);
    }

    original._retried = true;

    const renewedToken = await renewAccessToken();
    if (!renewedToken) {
      endSession();
      return Promise.reject(error);
    }

    original.headers.set("Authorization", `Bearer ${renewedToken}`);
    return api(original);
  },
);

// --- Endpoints ---------------------------------------------------------------

/** Autentica o usuário e devolve o par de tokens. */
export async function login(
  email: string,
  password: string,
): Promise<TokenResponse> {
  const response = await api.post<TokenResponse>("/auth/login", {
    email,
    password,
  });
  setTokens(response.data.access_token, response.data.refresh_token);
  return response.data;
}

/** Revoga a família de refresh tokens no backend. */
export async function logout(refresh: string): Promise<void> {
  await api.post("/auth/logout", { refresh_token: refresh });
}

/** Devolve o perfil do usuário autenticado. */
export async function getMe(): Promise<UserResponse> {
  const response = await api.get<UserResponse>("/users/me");
  return response.data;
}

/** Devolve os projetos visíveis ao usuário autenticado. */
export async function getProjects(): Promise<ProjectResponse[]> {
  const response = await api.get<ProjectResponse[]>("/projects");
  return response.data;
}
