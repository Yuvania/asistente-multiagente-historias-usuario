# Backend del equipo de agentes

Backend FastAPI del Agente Analista y del flujo multiagente con LangGraph (Analista, Asesor Técnico, Redactor-Revisor y Gestor de Cambios).

## Arquitectura

React se comunica con FastAPI (por el proxy de Vite en local; en Render, el mismo servicio sirve la interfaz). FastAPI orquesta los agentes con LangGraph; cada agente consulta su servidor MCP de solo lectura (Azure AI Search detrás, con copia local de respaldo) y habla directo con **Azure OpenAI** (`agentes/analista/core/azure_openai_service.py`, API v1). El modelo no recibe herramientas: el MCP lo ejecuta el backend. Las trazas van a Azure Application Insights si está configurado.

El endpoint `/api/analista/health` informa el despliegue configurado (`checks.modelo`, sin llamar al modelo), el registro MCP de cada agente, las trazas y el almacenamiento de documentos.

## Requisitos y configuración

- Python 3.12 en `agentes/analista/.venv`; Node.js 22 para la interfaz.
- Un recurso de Azure OpenAI con sus despliegues (principal y liviano).
- Las credenciales locales van en `.env` de la raíz, creado desde `agentes/analista/.env.example`; nunca se copian al frontend ni al repositorio.

## Instalación y arranque

Desde la raíz del repositorio:

```powershell
py -3.12 -m venv .\agentes\analista\.venv
& .\agentes\analista\.venv\Scripts\python.exe -m pip install -r .\agentes\analista\requirements.lock
if (-not (Test-Path .\.env)) { Copy-Item .\agentes\analista\.env.example .\.env }
npm run iniciar
```

`npm run iniciar` abre el backend (puerto 8000) y la interfaz (puerto 3000). A mano:

```powershell
& .\agentes\analista\.venv\Scripts\python.exe -m uvicorn agentes.analista.api.main:app --host 127.0.0.1 --port 8000 --workers 1
npm run dev
```

El backend usa un solo worker porque los flujos activos viven en memoria (se guardan en la base cada vez que esperan a una persona). No uses `--reload` durante las pruebas de flujos. Más detalle en [docs/GUIA-LOCAL.md](../../docs/GUIA-LOCAL.md).

### Cuota del modelo

Si Azure OpenAI limita las solicitudes y dice cuándo vuelve, la API publica `retry_at` y la pantalla muestra la hora; si no, informa que el tiempo es desconocido. Los reintentos automáticos de fallos pasajeros están en `core/reintento.py`.

## Pruebas locales

```powershell
& .\agentes\analista\.venv\Scripts\python.exe -m pytest .\agentes -q
npm test
npm run build
```

Las pruebas usan dobles para el modelo, Azure AI Search y la base: no contactan servicios externos ni equivalen a una generación real.

## Flujos

FastAPI monta `POST /api/workflows`, `GET /api/workflows/{workflow_id}` y `POST /api/workflows/{workflow_id}/resume`. Para la prueba manual: `npm run iniciar`, abre `http://localhost:3000`, crea una HU y completa las respuestas de Negocio; desde una HU aprobada, *Solicitar cambio* prueba el flujo de cambio. Consulta [la guía del paquete de conocimiento](../conocimiento/README.md) para el RAG.
