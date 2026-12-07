// Guarda de rota: só renderiza o conteúdo para usuário autenticado.
//
// Enquanto a sessão está sendo restaurada, mostra um indicador. Sem sessão,
// redireciona para /login.

import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "../lib/auth";

export function ProtectedRoute() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <p className="text-slate-600">Carregando...</p>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
}
