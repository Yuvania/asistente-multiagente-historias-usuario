#!/bin/bash
# Arranque dentro del contenedor: backend FastAPI (público) y, con MOTOR_MODELO=opencode (por defecto), OpenCode
# (solo interno). Con MOTOR_MODELO=azure los agentes hablan directo con Azure OpenAI y OpenCode no se inicia.
# Los secretos llegan por variables de entorno; no se imprimen.
set -eu

DATOS="${DATA_DIR:-/var/data}"
mkdir -p "$DATOS/opencode"
export XDG_DATA_HOME="$DATOS/opencode"
export ANALISTA_REPO_DB="${ANALISTA_REPO_DB:-$DATOS/repositorio.db}"
export OPENCODE_SERVER_URL="${OPENCODE_SERVER_URL:-http://127.0.0.1:4096}"

MOTOR="$(printf '%s' "${MOTOR_MODELO:-opencode}" | tr '[:upper:]' '[:lower:]')"
if [ "$MOTOR" != "azure" ]; then
  : "${OPENCODE_SERVER_PASSWORD:?Falta OPENCODE_SERVER_PASSWORD}"
fi

# Azure OpenAI: OpenCode arma la dirección con AZURE_RESOURCE_NAME; se deduce de AZURE_OPENAI_ENDPOINT
# (https://<recurso>.openai.azure.com/) si no viene definida.
if [ -z "${AZURE_RESOURCE_NAME:-}" ] && [ -n "${AZURE_OPENAI_ENDPOINT:-}" ]; then
  AZURE_RESOURCE_NAME="$(python -c 'import os, urllib.parse; print(urllib.parse.urlsplit(os.environ["AZURE_OPENAI_ENDPOINT"].strip()).hostname.split(".")[0])' 2>/dev/null || true)"
  export AZURE_RESOURCE_NAME
fi

# Credenciales de los proveedores del modelo, en el formato de auth.json de OpenCode:
# OpenCode Go (OPENCODE_API_KEY) y Azure OpenAI (AZURE_OPENAI_API_KEY, la misma de los embeddings).
umask 077
mkdir -p "$XDG_DATA_HOME/opencode"
python - <<'PY'
import json, os
ruta = os.path.join(os.environ["XDG_DATA_HOME"], "opencode", "auth.json")
datos = {}
clave_go = (os.environ.get("OPENCODE_API_KEY") or "").strip()
if clave_go:
    datos.update({proveedor: {"type": "api", "key": clave_go} for proveedor in ("opencode", "opencode-go")})
clave_azure = (os.environ.get("AZURE_OPENAI_API_KEY") or "").strip()
if clave_azure:
    datos["azure"] = {"type": "api", "key": clave_azure}
with open(ruta, "w", encoding="utf-8") as archivo:
    json.dump(datos, archivo)
proveedor = (os.environ.get("OPENCODE_PROVIDER_ID") or "opencode").strip()
if proveedor == "azure" and not clave_azure:
    print("Aviso: OPENCODE_PROVIDER_ID=azure pero falta AZURE_OPENAI_API_KEY; el agente no podrá usar el modelo.", flush=True)
elif proveedor != "azure" and not clave_go:
    print("Aviso: OPENCODE_API_KEY no está definida; el agente no podrá usar el modelo.", flush=True)
PY

# OpenCode debe arrancar desde la raíz del proyecto para cargar opencode.jsonc y el prompt.
cd /app

# El repositorio de código del Asesor y la carga del conocimiento en Pinecone los hace el backend
# al arrancar, en segundo plano (agentes/conocimiento/sincronizacion.py).
LISTA_PID=""
if [ "$MOTOR" != "azure" ]; then
  "${OPENCODE_BIN:-opencode}" serve --hostname 127.0.0.1 --port 4096 &
  LISTA_PID="$!"
else
  echo "Motor del modelo: Azure OpenAI directo (OpenCode no se inicia)."
fi

python -m uvicorn agentes.analista.api.main:app --host 0.0.0.0 --port "${PORT:-10000}" --workers 1 &
LISTA_PID="$LISTA_PID $!"

terminar() { kill $LISTA_PID 2>/dev/null || true; }
trap terminar TERM INT

# Si cualquiera de los procesos se cae, el contenedor termina y el hosting lo reinicia.
# shellcheck disable=SC2086
wait -n $LISTA_PID
CODIGO=$?
terminar
exit "$CODIGO"
