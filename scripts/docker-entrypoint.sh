#!/bin/bash
# Arranque dentro del contenedor: el backend FastAPI, que también sirve la interfaz. Los agentes hablan directo
# con Azure OpenAI; el conocimiento está en Azure AI Search y los documentos en Azure Blob Storage.
# Los secretos llegan por variables de entorno; no se imprimen.
set -eu

DATOS="${DATA_DIR:-/var/data}"
mkdir -p "$DATOS"
export ANALISTA_REPO_DB="${ANALISTA_REPO_DB:-$DATOS/repositorio.db}"

cd /app

# El repositorio de código del Asesor y la carga del conocimiento en Azure AI Search los hace el backend
# al arrancar, en segundo plano (agentes/conocimiento/sincronizacion.py).
exec python -m uvicorn agentes.analista.api.main:app --host 0.0.0.0 --port "${PORT:-10000}" --workers 1
