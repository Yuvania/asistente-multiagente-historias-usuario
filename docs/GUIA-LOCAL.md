# Guía de ejecución local — Historias de Usuario / equipo de agentes

**Entorno:** Windows + PowerShell

**Arquitectura:** React/Vite → FastAPI (Python) → LangGraph y MCP → Azure OpenAI (modelo) y Azure AI Search (conocimiento).

> **Importante:** los agentes hablan directo con Azure OpenAI; no hay que iniciar ningún servidor de modelos. El MCP de cada agente lo inicia el backend. Sin las claves de Azure AI Search, los agentes usan la copia local del conocimiento.

> Para publicar la aplicación con un URL y variables de entorno en un hosting, consulte [DESPLIEGUE.md](../DESPLIEGUE.md).

## Inicio rápido (un solo comando)

Después de la preparación inicial (entorno de Python y `.env` en la raíz), el entorno se levanta con:

```powershell
npm run iniciar          # o: .\scripts\entorno\iniciar-entorno.ps1
```

Abre una ventana por servicio (backend FastAPI y frontend Vite), espera a que cada puerto responda y muestra el estado del agente. Opciones:

- `.\scripts\entorno\iniciar-entorno.ps1 -Reiniciar`: cierra lo que esté usando los puertos 8000 y 3000 y vuelve a iniciar todo (úselo después de cambiar el `.env`).
- `npm run detener` o `.\scripts\entorno\detener-entorno.ps1`: cierra los dos servicios.

Si PowerShell bloquea el script, `npm run iniciar` ya lo ejecuta con `-ExecutionPolicy Bypass`.

## 1. Requisitos previos

- Node.js 22 y npm.
- Python **3.12** (utilizar expresamente 3.12).
- Un recurso de **Azure OpenAI** con un despliegue de modelo (por ejemplo `gpt-5.4-mini`) y, para el conocimiento, el despliegue `text-embedding-3-small` y un servicio de Azure AI Search (opcional en local).
- Trabajar desde la **raíz del repositorio**, con un archivo **`.env` en la raíz** (ignorado por Git).

```powershell
node --version
npm --version
py -3.12 --version
```

### Preparación inicial (solo la primera vez)

**Frontend** (desde la raíz):

```powershell
npm ci
```

**Backend Python** (desde la raíz):

```powershell
py -3.12 -m venv agentes\analista\.venv
& .\agentes\analista\.venv\Scripts\python.exe -m pip install -r .\agentes\analista\requirements.txt
```

Para repetir exactamente las versiones fijadas: `pip install -r .\agentes\analista\requirements.lock`.

### Configuración `.env`

```powershell
if (-not (Test-Path .\.env)) { Copy-Item .\agentes\analista\.env.example .\.env }
notepad .\.env
```

Como mínimo:

```dotenv
AZURE_OPENAI_ENDPOINT=https://<recurso>.openai.azure.com/
AZURE_OPENAI_API_KEY=<CLAVE_DEL_RECURSO>
AZURE_OPENAI_AUTENTICACION=clave
AZURE_OPENAI_MODELO=gpt-5.4-mini
AZURE_OPENAI_MODELO_LIVIANO=gpt-4.1-mini
```

- Opcional: `AZURE_SEARCH_ENDPOINT` y `AZURE_SEARCH_API_KEY` para usar el índice real; `MODELO_PRECIO_USD` para ver el costo; `APPLICATIONINSIGHTS_CONNECTION_STRING` para las trazas.
- **Nunca** compartir el `.env`, subirlo a Git ni copiar claves en el frontend o en un chat.
- Reiniciar **FastAPI** después de modificar `.env`.

## 2. Inicio manual — dos terminales PowerShell

### Terminal 1 — Backend FastAPI (puerto 8000)

```powershell
& .\agentes\analista\.venv\Scripts\python.exe -m uvicorn agentes.analista.api.main:app --host 127.0.0.1 --port 8000 --workers 1
```

- Esperar `Application startup complete`.
- **Mantener `--workers 1`**: los flujos activos viven en memoria.
- **No añadir `--reload`** durante las pruebas de flujos: al reiniciar se pierde ese estado.

### Terminal 2 — Frontend React / Vite

```powershell
npm run dev
```

Abre `http://localhost:3000`. Para previsualizar producción: `npm run build` y `npm run preview` (normalmente `http://localhost:4173/`).

## 3. Verificación rápida

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/analista/health' | ConvertTo-Json -Depth 8
```

La ruta correcta es **`/api/analista/health`**. `checks.modelo` muestra el despliegue configurado (sin llamar al modelo: no gasta tokens) y `checks.mcp` el servidor MCP de cada agente. HTTP 200 confirma que FastAPI respondió, pero no demuestra que el modelo pueda generar: solo una respuesta real lo confirma.

En el panel del Agente Analista se ven por separado **Backend conectado**, **Modelo conectado** y **Generación del modelo sin verificar**.

## 4. Errores conocidos y solución

| Síntoma | Qué revisar |
|---|---|
| `ECONNREFUSED 127.0.0.1:8000` en Vite / **Backend desconectado** | FastAPI no se inició o se cerró; ejecutar la **Terminal 1**. |
| `404 /health` | Usar `/api/analista/health`. |
| **Modelo desconectado** / `checks.modelo.status: unavailable` | Falta `AZURE_OPENAI_ENDPOINT`, la clave o el modelo; `checks.modelo.rejection_reason` dice cuál. |
| `MODEL_AUTH_FAILED` | La clave de Azure OpenAI no es válida o no corresponde al recurso. |
| `MODEL_INCOMPATIBLE` / `MODEL_UNAVAILABLE` | El despliegue de `AZURE_OPENAI_MODELO` no existe en el recurso; revise el nombre en Azure AI Foundry. |
| **Cuota agotada (429)** / `MODEL_RATE_LIMITED` | Azure limitó las solicitudes. Si informa cuándo vuelve, la pantalla lo muestra; si no, reintentar más tarde. |
| `PRESUPUESTO_AGOTADO` | Se llegó al tope de `PRESUPUESTO_HISTORIA_USD` o `PRESUPUESTO_MENSUAL_USD`. |
| **Timeout** / `TURN_TIMEOUT` | La generación superó `ANALISTA_TURN_TIMEOUT_SECONDS`. El mensaje se conserva para reintentar. |
| Cambios del frontend no se ven en `preview` | Detener preview, ejecutar `npm run build` y reiniciar `npm run preview`. |

## 5. Detener los servicios

`npm run detener`, o **Ctrl+C** en cada terminal. Al detener FastAPI se pierden los flujos que no estaban esperando a una persona (los que esperan quedan guardados en la base).

## Repositorio de HU y lecciones (memoria de largo plazo)

El backend guarda los datos en una base MySQL compatible (TiDB Cloud Starter en Render) indicada con `DATABASE_URL`; sin esa variable crea un SQLite local en `agentes/analista/data/repositorio.db` (ignorado por Git; se puede cambiar con `ANALISTA_REPO_DB`). Los agentes solo leen lo aprobado: HU aprobadas por el Product Owner y lecciones aprendidas aprobadas. Para empezar de cero en local, detenga el backend y borre ese archivo.
