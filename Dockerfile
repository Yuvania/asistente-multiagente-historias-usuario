# Imagen única: interfaz React compilada + backend FastAPI (los agentes hablan directo con Azure OpenAI).
# Se publica como un solo servicio con un solo URL (ver DESPLIEGUE.md).

# 1) Compila la interfaz
FROM node:22-slim AS interfaz
WORKDIR /compilacion
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
# Valores de compilación (Render los entrega como argumentos si están definidos en Environment).
ARG VITE_PREFIJO_HU
ARG VITE_ANIO
ARG VITE_VERSION
COPY index.html vite.config.js ./
COPY src ./src
RUN npm run build

# 2) Imagen final
# Debian 12 (bookworm) fijo: es la versión que soporta el controlador ODBC 18 de Microsoft.
FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 MALLOC_ARENA_MAX=2
# git: el Asesor Técnico descarga (solo lectura) el repositorio de código que revisa.
# msodbcsql18: controlador ODBC 18 para Azure SQL Database (DATABASE_URL=mssql://...).
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates curl gnupg \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && echo "deb [arch=amd64,arm64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" \
       > /etc/apt/sources.list.d/microsoft-prod.list \
    && apt-get update && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
    && apt-get purge -y --auto-remove gnupg curl \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1000 app && mkdir -p /var/data && chown app:app /var/data
WORKDIR /app

COPY agentes/analista/requirements.txt agentes/analista/requirements.txt
RUN pip install -r agentes/analista/requirements.txt

COPY --from=interfaz /compilacion/dist ./dist
COPY agentes ./agentes
COPY ejemplos/matricula_demo ./ejemplos/matricula_demo
COPY scripts/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
COPY scripts/diagnostics/docker-fixture-smoke.py ./scripts/diagnostics/docker-fixture-smoke.py
RUN chmod +x /usr/local/bin/docker-entrypoint.sh && chown -R app:app /app

USER app
ENV DATA_DIR=/var/data
EXPOSE 10000
CMD ["/usr/local/bin/docker-entrypoint.sh"]
