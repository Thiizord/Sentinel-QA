// Dashboard do usuário autenticado.
//
// Mostra a saudação, a lista de projetos (GET /projects) e o botão de saída
// (POST /auth/logout).

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { getProjects, ProjectResponse } from "../lib/api";
import { useAuth } from "../lib/auth";

export function Dashboard() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [projects, setProjects] = useState<ProjectResponse[] | null>(null);
  const [error, setError] = useState(false);
  const [leaving, setLeaving] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function loadProjects() {
      try {
        const data = await getProjects();
        if (!cancelled) {
          setProjects(data);
        }
      } catch {
        if (!cancelled) {
          setError(true);
        }
      }
    }

    void loadProjects();

    return () => {
      cancelled = true;
    };
  }, []);

  async function handleLogout() {
    setLeaving(true);
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-4xl items-center justify-between px-4 py-4">
          <div>
            <h1 className="text-lg font-semibold text-slate-900">
              Olá, {user?.name}
            </h1>
            <p className="text-sm text-slate-600">{user?.email}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            disabled={leaving}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {leaving ? "Saindo..." : "Sair"}
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-4 py-8">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Projetos
        </h2>

        {error ? (
          <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            Erro ao carregar projetos
          </p>
        ) : null}

        {!error && projects === null ? (
          <p className="text-slate-600">Carregando...</p>
        ) : null}

        {!error && projects !== null && projects.length === 0 ? (
          <p className="text-slate-600">Nenhum projeto ainda</p>
        ) : null}

        {!error && projects !== null && projects.length > 0 ? (
          <ul className="grid gap-4 sm:grid-cols-2">
            {projects.map((project) => (
              <li
                key={project.id}
                className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm"
              >
                <h3 className="font-semibold text-slate-900">{project.name}</h3>
                {project.description ? (
                  <p className="mt-1 text-sm text-slate-600">{project.description}</p>
                ) : null}
              </li>
            ))}
          </ul>
        ) : null}
      </main>
    </div>
  );
}
