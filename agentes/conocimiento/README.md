# Paquete de conocimiento

El conocimiento de los agentes (RAG) vive en **Azure AI Search**, con embeddings de **Azure OpenAI** (`text-embedding-3-small`, 1024 dimensiones). Las búsquedas son híbridas: palabras y significado. Antes estaba en Pinecone; ese cliente se quitó. Configuración en `DESPLIEGUE.md`, sección «Conocimiento en Azure AI Search».

## Índice y namespaces

Un índice (`AZURE_SEARCH_INDEX`, `historias-usuario` por defecto). AI Search no tiene namespaces: cada documento lleva un campo `namespace` y toda consulta filtra por él. Los únicos namespaces permitidos son:

- `glosario`
- `estandares`
- `checklist`
- `hu_aprobadas`
- `lecciones`
- `codigo`

El backend valida namespace, rol, tipo de fuente y referencias. Las herramientas de recuperación son de solo lectura; la escritura solo ocurre en la carga automática (`sincronizacion.py`) o en la CLI de ingesta.

## Piezas

| Pieza | Archivo |
|---|---|
| Cliente de Azure AI Search y embeddings (API REST, sin SDK) | `azure_service.py` |
| Configuración y fábrica del cliente | `proveedor.py` |
| Carga automática al arrancar y al aprobar HU o lecciones | `sincronizacion.py` |
| Ingesta (CLI) | `ingesta.py` |
| Recuperación por rol, con citas y copia local de respaldo | `retrieval.py` |
| Similitud por significado (preguntas ya respondidas) | `similitud.py` |
| Repositorio de código del Asesor | `repositorio_codigo.py` |

## Preparación e ingesta

Desde la raíz del repositorio, prepara y valida todas las fuentes localmente, sin llamadas remotas:

```powershell
python -m agentes.conocimiento.ingesta --fuente todas --dry-run
```

Activa el entorno `.venv` del proyecto antes de usar `python`, o reemplázalo por `& .\agentes\analista\.venv\Scripts\python.exe`. El modo dry-run no construye el cliente del índice ni escribe nada. Como `--fuente todas` también lee el Repositorio de HU, si `DATABASE_URL` está definida puede consultar TiDB.

Carga manual (normalmente no hace falta: la carga automática lo hace al arrancar):

```powershell
python -m agentes.conocimiento.ingesta --fuente todas --crear-indice
```

`--crear-indice` crea el índice si falta y lo valida si ya existe.

## Procedencia y respaldo

Cada fuente informa su `backend` real. `status=degraded` indica que Azure AI Search falló, no está configurado o la carga inicial está en curso, y que se aplicó la copia local. `backend=local` significa que el resultado vino de las fuentes locales; `backend=none`, que no hubo resultados locales. `backend=azure` solo se informa para resultados devueltos por Azure AI Search.

## Secretos

`AZURE_SEARCH_API_KEY` y `AZURE_OPENAI_API_KEY` se leen del entorno del backend. Configúralas fuera del repositorio (en Render, con `sync: false`); no incluyas claves reales en `.env.example`, documentación, fuentes ficticias o logs. Nunca se exponen al frontend.
