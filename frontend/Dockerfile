# ==============================================================================
# Frontend Sentinel QA — build de produção multi-stage.
#
# Stage 1 (builder): compila os assets com Vite.
# Stage 2 (runtime):  serve os arquivos estáticos com nginx.
#
# O container final NÃO contém Node.js nem as dependências de build —
# apenas nginx e os arquivos estáticos gerados.
# ==============================================================================

# --- Stage 1: build -----------------------------------------------------------
FROM node:20-alpine AS builder

WORKDIR /app

# Copiar apenas os manifestos primeiro aproveita o cache de camadas do Docker:
# a instalação de dependências só é refeita quando o lockfile muda.
COPY package.json package-lock.json ./
RUN npm ci

# Copiar o restante do código-fonte e compilar.
COPY . .
RUN npm run build


# --- Stage 2: runtime ---------------------------------------------------------
FROM nginx:1.27-alpine AS runtime

# Configuração própria: SPA fallback, cache de assets e proxy da API.
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Artefatos compilados no stage anterior.
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://127.0.0.1/healthz || exit 1

CMD ["nginx", "-g", "daemon off;"]
