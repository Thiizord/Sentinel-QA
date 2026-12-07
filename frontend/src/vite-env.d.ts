/// <reference types="vite/client" />

// Tipagem das variáveis de ambiente injetadas pelo Vite.
interface ImportMetaEnv {
  /** URL base da API. Vazio/vazio em dev: o cliente usa o proxy /api. */
  readonly VITE_API_BASE_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

/**
 * Declaração mínima do global `process`.
 *
 * O `vite.config.ts` usa `process.env.VITE_API_BASE_URL` para a URL alvo do
 * proxy de desenvolvimento. O projeto não instala `@types/node` e o
 * `tsconfig.json` define `"types": []`, de modo que os tipos do Node não
 * estão disponíveis para a checagem.
 *
 * Em vez de adicionar uma dependência fora da lista fechada de
 * devDependencies da tarefa, declara-se apenas o que é usado.
 *
 * Atenção: se `@types/node` for adicionado no futuro, esta declaração deve
 * ser removida — o symbol `process` passaria a estar declarado duas vezes.
 */
declare const process: {
  env: Record<string, string | undefined>;
};
