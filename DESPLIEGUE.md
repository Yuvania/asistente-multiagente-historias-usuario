# Despliegue

> **Desde diciembre de 2026 la aplicación se publica en Azure Container Apps**, con las claves en Azure Key Vault y el despliegue desde GitHub Actions: ver [docs/despliegue-azure.md](docs/despliegue-azure.md). Render queda como respaldo mientras se confirma Azure; lo que sigue describe ese respaldo y la configuración de cada servicio de Azure, que vale para los dos.

## Render (respaldo)

La aplicación (interfaz y backend del equipo de agentes) se publica como **un solo servicio con un solo URL** en Render. Cada cambio que llega a `main-azure` se despliega solo. Los servicios de apoyo están en Azure: Azure OpenAI (modelo y embeddings), Azure AI Search (conocimiento), Azure Blob Storage (documentos de la HU), Application Insights (trazas) y Microsoft Entra ID (inicio de sesión). Los datos viven en TiDB Cloud.

El Blueprint mantiene un único Web Service Docker. La imagen incluye React compilado y FastAPI; FastAPI corre con un worker. `/healthz` es el health check ligero de Render y queda exento de autenticación.

**Alcance verificado:** el servicio despliega los cuatro agentes del flujo de HU (Analista, Asesor Técnico, Redactor-Revisor y Gestor de Cambios) orquestados con LangGraph, más el Agente de Pruebas (que trabaja en GitHub Actions al diagnosticar pruebas fallidas), con pausas para las decisiones humanas guardadas en la base de datos, conocimiento en Azure AI Search (con copia local de respaldo) y un servidor MCP de solo lectura por agente. El health detallado `/api/analista/health` verifica la configuración del modelo, el prompt y que cada servidor MCP exponga exactamente las herramientas de su agente.

## Antes y ahora

| Para qué | Antes | Ahora |
|---|---|---|
| Conocimiento (RAG) | Pinecone | Azure AI Search, con embeddings de Azure OpenAI |
| Documentos de la HU | Backblaze B2 (compatible con S3) | Azure Blob Storage |
| Trazas y observabilidad | Langfuse | Azure Application Insights |
| Modelo de lenguaje | OpenCode Server con OpenCode Go (GLM) | Azure OpenAI directo |
| Inicio de sesión | Usuario y contraseña de la aplicación | Microsoft Entra ID |

Las variables de los servicios anteriores ya no se leen y se pueden borrar de Render: `OPENCODE_*`, `MOTOR_MODELO`, `PINECONE_*`, `BUSCADOR_CONOCIMIENTO`, `LANGFUSE_*`, `ALMACENAMIENTO_*` y, con Entra, `ACCESO_USUARIO` y `ACCESO_CLAVE`.

## Flujo de trabajo

1. Trabajas en local: `npm run iniciar` (con tu `.env`).
2. Subes los cambios a `main-azure` (o abres un PR hacia ella).
3. Render construye la imagen y publica la nueva versión sin intervención.
4. El equipo entra por el URL de Render con su cuenta de Microsoft.

## Primera vez

1. En Render: **New → Blueprint** y selecciona el repositorio. Render lee `render.yaml`.
2. Completa los valores que se piden (no se guardan en el repositorio). Los de Azure se explican en las secciones de abajo.

| Variable | Qué es |
|---|---|
| `AZURE_OPENAI_*` | El modelo de los agentes y los embeddings. Ver «Modelo en Azure OpenAI». |
| `AZURE_SEARCH_*` | El conocimiento de los agentes. Ver «Conocimiento en Azure AI Search». |
| `AZURE_STORAGE_*` | Los documentos de la HU. Ver «Documentos en Azure Blob Storage». |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | Las trazas. Ver «Observabilidad en Application Insights». |
| `AUTENTICACION`, `ENTRA_*` | Inicio de sesión con Microsoft. Ver «Inicio de sesión con Microsoft». |
| `SESION_SECRETO` | Secreto para firmar las sesiones (obligatorio con Entra). Se genera con `python -c "import secrets; print(secrets.token_urlsafe(48))"` y no se pega en ningún chat. Al cambiarlo, todos vuelven a ingresar una vez. |
| `DATABASE_URL` | La base de datos: Azure SQL Database (`mssql://…`) o TiDB (`mysql://…`). Ver «Base de datos». |
| `TEAMS_WEBHOOK_URL` (opcional) | URL del flujo de Teams que recibe el aviso «Historia lista para su aprobación». Sin ella no se envía nada a Teams (las Notificaciones de la aplicación funcionan igual). |
| `APP_URL` (opcional) | Dirección pública de la aplicación para el enlace del aviso. En Render se usa `RENDER_EXTERNAL_URL` si falta. |
| `FLUJOS_SIMULTANEOS` (opcional) | Cuántos flujos de agentes trabajan a la vez en segundo plano (2 por defecto, máximo 10); los demás esperan en cola y ven su puesto. |
| `GITHUB_PRUEBAS_TOKEN` (opcional) | Token *fine-grained* de GitHub con **Actions: Read and write** solo sobre el repositorio que despliega Render. Conecta Mantenimiento › Pruebas automatizadas con GitHub Actions. Ver [docs/pruebas-automatizadas.md](docs/pruebas-automatizadas.md). |

3. Ya vienen definidas en `render.yaml`: `ANALISTA_PUBLICO=1`, el índice y los embeddings de Azure AI Search, el contenedor de documentos, el repositorio del Asesor y el transporte MCP.
4. Espera el primer despliegue (varios minutos), abre `https://<nombre>.onrender.com` y entra con Microsoft.
5. Verifica con `https://<nombre>.onrender.com/api/analista/health` y crea una historia de prueba.

## Inicio de sesión con Microsoft (Entra ID)

Entra ID dice **quién** es la persona (contraseña, verificación en dos pasos, bajas); la aplicación sigue decidiendo **qué puede hacer** (Seguridad › Usuarios y Roles y acciones). No exige alojar la aplicación en Azure.

- **Variables:** `AUTENTICACION=entra`, `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET` (si falta alguna, el servicio no inicia), `ENTRA_ADMIN_INICIAL_OID` (el Id. de objeto de la persona que entra como primer Administrador) y `SESION_SECRETO`. Con Entra la seguridad siempre está activa: `ACCESO_USUARIO` y `ACCESO_CLAVE` ya no hacen falta.
- **Cómo funciona:** el botón «Iniciar sesión con Microsoft» lleva a `/api/analista/sesion/entrar`, que redirige a Microsoft (flujo de código con PKCE, con MSAL Python en el backend). Microsoft vuelve a `/api/analista/sesion/callback`; el backend valida el estado, el nonce, la audiencia, el emisor y que la persona sea del directorio, y deja la sesión en una cookie `HttpOnly`, `Secure` y `SameSite=Lax` (el navegador nunca ve un token de Microsoft ni de la aplicación). Lo que cambia datos exige además el encabezado `X-Historias-Solicitud`, que otro sitio no puede poner.
- **Primer ingreso:** la persona se crea **sin roles**; quien administra se los asigna en Seguridad › Usuarios. La persona de `ENTRA_ADMIN_INICIAL_OID` entra como Administrador.
- **Contraseñas locales:** con `AUTENTICACION=entra` no se aceptan (ni para entrar ni para crear o cambiar usuarios).
- **Cerrar sesión:** invalida todas las sesiones de la persona en la aplicación y cierra también la de Microsoft.
- **Registro de la aplicación en Entra:** plataforma *Web*, URI de redirección `https://<servicio>.onrender.com/api/analista/sesion/callback` (y las de `localhost` para desarrollo), permiso `User.Read` y, en la aplicación empresarial, «¿Asignación requerida?» = Sí con las personas asignadas. El secreto de cliente vence: se rota en Entra y en Render antes de la fecha.
- **La dirección pública** sale de `RENDER_EXTERNAL_URL` (Render la pone sola) o de `ENTRA_URL_BASE`.
- **Desarrollo y CI:** siguen en modo local (sin `AUTENTICACION`, o con `ACCESO_USUARIO` y `ACCESO_CLAVE` para probar los permisos). Contra producción solo corre la prueba rápida sin sesión.

## Modelo en Azure OpenAI

Los agentes hablan directo con Azure OpenAI (`agentes/analista/core/azure_openai_service.py`), por la API v1 (`/openai/v1/chat/completions`): no hay versión de API que mantener. El modelo no recibe herramientas: el MCP lo ejecuta el backend.

1. **Modelos disponibles:** en Cloud Shell, `az cognitiveservices account list-models -g <grupo> -n <recurso> --query "[?contains(name,'mini') || contains(name,'nano')].{modelo:name, version:version}" -o table`.
2. **Despliegues:** uno principal (Analista, Redactor-Revisor) y uno liviano (Asesor Técnico, Gestor de Cambios, Agente de Pruebas). Hoy: `gpt-5.4-mini` (DataZoneStandard) y `gpt-4.1-mini` (GlobalStandard). Si la cuota de un tipo de despliegue es 0, `az cognitiveservices usage list -l <región>` muestra cuál tiene cuota.
3. **Variables:**

   | Variable | Valor |
   |---|---|
   | `AZURE_OPENAI_ENDPOINT` | `https://<recurso>.openai.azure.com/` (el mismo de los embeddings) |
   | `AZURE_OPENAI_API_KEY` | La clave del recurso (con `AZURE_OPENAI_AUTENTICACION=clave`) |
   | `AZURE_OPENAI_AUTENTICACION` | `clave`, `entra` (sin clave de API: la aplicación de `ENTRA_*` pide un token; asignarle el rol **Cognitive Services OpenAI User**) o `identidad` (*managed identity*, cuando la app corre en Azure) |
   | `AZURE_OPENAI_MODELO` | Nombre del despliegue principal |
   | `AZURE_OPENAI_MODELO_LIVIANO` | Nombre del despliegue liviano (vacío: todos usan el principal) |
   | `MODELO_PRECIO_USD` | Precio por millón de tokens de cada despliegue, en JSON. Ejemplo: `{"gpt-5.4-mini": {"input": 0.825, "output": 4.95, "cache": {"read": 0.0825}}}`. **Necesario** para que el costo y los topes cuenten |
   | `PRESUPUESTO_HISTORIA_USD`, `PRESUPUESTO_MENSUAL_USD` | Topes de gasto en dólares reales (por historia y por mes; `0` los desactiva). Al llegar, el flujo se detiene y pasa a una persona |

4. Pon además un presupuesto con alerta en Azure (*Administración de costos › Presupuestos*). `/api/analista/health` muestra el proveedor y el modelo en `checks.modelo`, sin llamar al modelo, y avisa si falta el precio.

## Conocimiento en Azure AI Search

El conocimiento de los agentes (glosario, estándares, checklist, HU aprobadas, lecciones y código) está en Azure AI Search con embeddings de Azure OpenAI. Las búsquedas son híbridas: palabras y significado.

1. **Azure AI Search:** crea un servicio «AI Search» (nivel **Gratis** para probar: 50 MB, 3 índices, sin SLA; o **Basic**). Copia la URL y la clave de administración.
2. **Embeddings:** en el recurso de Azure OpenAI, despliega **text-embedding-3-small** con ese nombre.
3. **Render:** `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_API_KEY` (y las de Azure OpenAI de arriba). `AZURE_SEARCH_INDEX`, `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` y `AZURE_OPENAI_EMBEDDING_DIMENSION` vienen en `render.yaml`.
4. **Carga automática:** al arrancar, en segundo plano, el backend descarga el repositorio del Asesor, crea el índice si falta y carga solo las fuentes que cambiaron o que están vacías (huella por fuente en la tabla `sincronizacion_conocimiento`). Al aprobar, editar o eliminar una HU, o al aprobar una lección, recarga la fuente `repositorio`. En los logs: `Conocimiento (Azure AI Search): {...}`. Mientras dura la carga inicial, o si el índice no responde, las búsquedas usan la copia local (`status=degraded`).
5. `CONOCIMIENTO_SINCRONIZACION_AUTOMATICA=0` desactiva la carga automática; a mano: `python -m agentes.conocimiento.ingesta --fuente todas --crear-indice`.

AI Search no tiene namespaces: cada documento lleva un campo `namespace` y toda consulta filtra por él. El código está en `agentes/conocimiento/azure_service.py` (API REST, sin SDK adicional).

## Documentos en Azure Blob Storage

La HU firmada y las adendas se guardan en Azure Blob Storage.

1. **Directiva:** si la suscripción limita los tipos de recursos, permite `Microsoft.Storage/storageAccounts` (y, si la directiva los revisa, `.../blobServices` y `.../blobServices/containers`).
2. **Cuenta de almacenamiento:** rendimiento **Estándar**, redundancia **LRS**, nivel **Frecuente (Hot)**, sin acceso anónimo a blobs. En *Protección de datos* activa el **versionado de blobs** y la **eliminación temporal** (7 días): un archivo eliminado queda recuperable. Costo: unos 0,018 US$ por GB al mes.
3. **Render:** `AZURE_STORAGE_ACCOUNT` y `AZURE_STORAGE_KEY` (key1). No hace falta crear el contenedor: el backend crea `documentos-hu` (privado) con el primer archivo. Sin estas variables, la pestaña Documentos explica que falta configurarlo.
4. `DOCUMENTO_TAMANO_MAXIMO_MB` (10 por defecto): solo PDF, Word (.docx) y Excel (.xlsx), sin macros.

El código está en `agentes/documentos/almacenamiento_azure_service.py` (API REST con firma «Shared Key», sin SDK adicional).

## Observabilidad en Application Insights

Las trazas de los agentes van a Azure Application Insights. Solo viajan metadatos (ids, agente, etapa, estado, códigos de error, duración, tokens y costo), nunca el texto de la HU ni las respuestas del modelo.

1. **Directiva:** permite `Microsoft.Insights/components` y `Microsoft.OperationalInsights/workspaces` si la suscripción los limita.
2. **Recurso:** crea un «Application Insights» (basado en área de trabajo). En el área de trabajo, *Uso y costos estimados › Límite diario*: pon un límite bajo (por ejemplo 0,1 GB/día). Los primeros 5 GB al mes son gratis.
3. **Render:** la **Cadena de conexión** del recurso en `APPLICATIONINSIGHTS_CONNECTION_STRING`.
4. **Dónde mirar:** *Búsqueda de transacciones* (filtra por `session_Id` = id de la HU), *Mapa de aplicación*, *Rendimiento* y *Registros* (KQL; por ejemplo, el costo por historia con `dependencies | where type == "LLM" | summarize sum(todouble(customMeasurements.costo_usd)) by session_Id`).
5. `/api/analista/health` muestra `checks.app_insights` (`ok`, `degraded` o `disabled`). La pantalla Mantenimiento › Observabilidad funciona aunque no esté configurado.

El envío es en segundo plano, por lotes cada 5 segundos y por la API de ingesta REST: si Application Insights falla, los agentes siguen.

## Variables de entorno

Se cambian en el panel de Render (**Environment**); al guardar, Render reinicia el servicio.

| Variable | Obligatoria | Uso |
|---|---|---|
| `ANALISTA_PUBLICO` | Sí en Render | Con `1` el servicio no inicia sin seguridad (Entra, o usuario y clave locales). |
| `AUTENTICACION` | Sí en Render | `entra` (Microsoft Entra ID). Sin ella, usuario y contraseña locales (desarrollo). |
| `SESION_SECRETO` | Con Entra | Firma de las sesiones. |
| `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`, `ENTRA_ADMIN_INICIAL_OID` | Con Entra | Ver «Inicio de sesión con Microsoft». |
| `ACCESO_USUARIO`, `ACCESO_CLAVE` | Solo sin Entra | Administrador inicial con contraseña (desarrollo y CI). |
| `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_AUTENTICACION` | Sí | Recurso de Azure OpenAI y cómo autenticarse. |
| `AZURE_OPENAI_MODELO`, `AZURE_OPENAI_MODELO_LIVIANO` | Sí / No | Despliegues principal y liviano (model router). |
| `MODELO_PRECIO_USD` | Sí | Precio por millón de tokens de cada despliegue (JSON). |
| `PRESUPUESTO_HISTORIA_USD`, `PRESUPUESTO_MENSUAL_USD` | No | Topes de gasto por historia y por mes (`0` los desactiva). |
| `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_API_KEY` | Sí | Azure AI Search. Sin ellas, los agentes usan la copia local. |
| `AZURE_SEARCH_INDEX`, `AZURE_OPENAI_EMBEDDING_DEPLOYMENT`, `AZURE_OPENAI_EMBEDDING_DIMENSION` | No | Índice (`historias-usuario`), despliegue de embeddings (`text-embedding-3-small`) y dimensión (`1024`). |
| `CONOCIMIENTO_SINCRONIZACION_AUTOMATICA` | No | `1` (por defecto): carga automática del conocimiento. `0`: solo carga manual. |
| `AZURE_STORAGE_ACCOUNT`, `AZURE_STORAGE_KEY`, `AZURE_STORAGE_CONTAINER` | Sí / Sí / No | Documentos de la HU (`documentos-hu` por defecto). |
| `DOCUMENTO_TAMANO_MAXIMO_MB` | No | Tamaño máximo de cada documento adjunto (10 por defecto). |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | No | Trazas en Azure Application Insights. |
| `DATABASE_URL` | Sí en Render | Cadena de conexión de Azure SQL Database o de TiDB Cloud Starter. Sin ella se usa un SQLite local que **se pierde** en cada despliegue. |
| `DATABASE_SSL` | No | Con `0` desactiva TLS hacia la base (solo para una base local). |
| `ANALISTA_REPO_DB` | No | Ruta del SQLite local cuando no hay `DATABASE_URL` (desarrollo). |
| `SISTEMA_REVISION_DIAS` | No | Cada cuántos días se revisa solo el código de todos los sistemas (15; admite decimales, por ejemplo 0.5). Al crear un sistema su código se lee de inmediato. El repositorio de cada sistema se registra en Mantenimiento › Sistemas (https, **sin credenciales en la URL**); ya no hay un repositorio fijo. |
| `REPOSITORIO_AZURE_DEVOPS_CON_ENTRA` | No | `true`: los repositorios privados de Azure DevOps se leen con la identidad de la aplicación en Entra ID (las mismas `ENTRA_*`). Ver [docs/repositorios-privados.md](docs/repositorios-privados.md). |
| `REPOSITORIO_TOKEN_AZURE_DEVOPS` | No | PAT de Azure DevOps con **Code (Read)** para repositorios privados (si no se usa Entra ID). |
| `REPOSITORIO_TOKEN_GITHUB` | No | Token *fine-grained* de GitHub con **Contents: Read-only** para repositorios privados. |
| `ANALISTA_MCP_TRANSPORTE` | No | `memoria` (recomendado en Render) o `stdio` (cada servidor MCP en su propio proceso). |
| `ANALISTA_TURN_TIMEOUT_SECONDS` | No | Tiempo máximo por agente, en segundos (90 por defecto; 300 en `render.yaml`, el máximo). |
| `ANALISTA_UMBRAL_SIMILITUD_VACIO` | No | Similitud (0 a 1, `0.9` por defecto) a partir de la cual un vacío se considera el mismo tema que una pregunta ya respondida. |
| `REINICIO_DATOS` | No | Reinicio de los datos de prueba. Un texto nuevo (por ejemplo, la fecha) borra **una sola vez**, al arrancar: historias con sus revisiones, cambios, preguntas y bitácora; documentos (en la base y en Blob); consumo y métricas; lecciones; y los usuarios que no son de Entra (solo si existe un Administrador de Entra activo). Usuarios de Entra, roles, acciones, bitácora de seguridad y sistemas se conservan. Repetir el mismo texto no vuelve a borrar. |
| `REINICIO_BITACORA` | No | Un texto nuevo vacía **una sola vez** la bitácora de seguridad y deja una entrada «Bitácora reiniciada». Repetir el mismo texto no vuelve a borrar. |
| `GITHUB_PRUEBAS_TOKEN` | No | Token de GitHub para Mantenimiento › Pruebas automatizadas. |
| `GITHUB_PRUEBAS_REPOSITORIO`, `GITHUB_PRUEBAS_RAMA` | No | Solo fuera de Render. En Render salen de `RENDER_GIT_REPO_SLUG` y `RENDER_GIT_BRANCH`. |
| `TEAMS_WEBHOOK_URL`, `APP_URL`, `FLUJOS_SIMULTANEOS` | No | Ver «Primera vez». |
| `VITE_ANIO`, `VITE_VERSION`, `VITE_PREFIJO_HU` | No | Pie de página y prefijo de la HU. Son de **compilación**: al cambiarlos Render vuelve a construir la imagen. |

## Pruebas automatizadas (GitHub Actions)

**Mantenimiento › Pruebas automatizadas** arranca el workflow `.github/workflows/pruebas-e2e.yml` del mismo repositorio que despliega Render. Las pruebas corren en GitHub y las evidencias quedan ahí. Solo hace falta `GITHUB_PRUEBAS_TOKEN` (contra producción solo corre la prueba rápida sin sesión). Para que el Agente de Pruebas explique los fallos: en GitHub, *Settings › Secrets and variables › Actions*, el secret `AZURE_OPENAI_API_KEY` y la variable `AZURE_OPENAI_ENDPOINT` (opcional: `AZURE_OPENAI_MODELO`, `gpt-4.1-mini` por defecto). Paso a paso: [docs/pruebas-automatizadas.md](docs/pruebas-automatizadas.md).

## Con Docker en cualquier computadora

`docker-compose.yml` levanta la misma imagen de Render: `docker compose up --build` y se abre `http://localhost:10000`. Las variables van en `.env.docker` (plantilla: `.env.docker.example`; no se versiona). Ver el README, sección «Ejecución con Docker».

## Aviso por Teams al Product Owner

Está preparado pero apagado: sin `TEAMS_WEBHOOK_URL` no se envía nada. Cuando una historia queda lista para aprobar, la aplicación envía una tarjeta a Teams con el título, quién la creó y el enlace para decidir.

1. En Teams, abra la app **Workflows** y cree un flujo con la plantilla «Post to a chat when a webhook request is received» (o a un canal).
2. Elija el chat con el Product Owner (o el canal del equipo) y guarde. Copie la URL que muestra el flujo.
3. En Render, agregue la variable `TEAMS_WEBHOOK_URL` con esa URL. No se versiona: contiene la firma del flujo.

## Base de datos: Azure SQL Database

Plan elegido para el prototipo: **Básico (DTU)**, 5 DTU y 2 GB, US$4,99 al mes fijos.

1. Portal de Azure › **Bases de datos SQL** › Crear (no aplicar la oferta gratuita, que es serverless). Servidor
   nuevo con autenticación de SQL y de Entra; **Proceso y almacenamiento › Básico**; copias **LRS**; Defender
   «Ahora no».
2. **Redes:** punto de conexión público y «Permitir que los servicios de Azure accedan». Mientras la app esté en
   Render, agregue las IP de salida de Render (panel del servicio › *Connect › Outbound*).
3. En Render, `DATABASE_URL` con este formato (la clave con caracteres especiales va codificada, `@` → `%40`):

   ```
   mssql://USUARIO:CLAVE@SERVIDOR.database.windows.net:1433/historias-usuario
   ```

   La aplicación agrega el controlador «ODBC Driver 18 for SQL Server» y `Encrypt=yes`. La imagen de Docker ya
   trae el controlador. Las tablas se crean solas al arrancar; para empezar en limpio no hace falta reiniciar.
4. Volver a TiDB es cambiar `DATABASE_URL` otra vez: los datos de cada base quedan donde estaban.

Las mismas pruebas de los repositorios corren en el CI contra SQL Server (job `sqlserver`).

## Base de datos (TiDB Cloud Starter)

Las historias, el Repositorio de HU, las lecciones, los sistemas, los usuarios y los flujos en proceso se guardan en una base MySQL compatible, así que **no se pierden** al reiniciar o redesplegar.

1. Crea un **Starter cluster** gratuito en TiDB Cloud (región cercana a la del servicio en Render).
2. En el cluster pulsa **Connect**, elige el conector **PyMySQL** y genera la contraseña.
3. Arma la URL: `mysql+pymysql://USUARIO:CLAVE@HOST:4000/BASE` (codifica los caracteres especiales de la clave, por ejemplo `@` → `%40`).
4. En Render, `DATABASE_URL` con esa URL.

Notas:

- Las tablas se crean solas al iniciar; no hay que ejecutar scripts.
- **Identificadores:** cada registro tiene un `id` GUID aleatorio y, aparte, un `codigo` legible (`HU-CODIGO-001`, `LEC-001`).
- **Esquema anterior:** si el servicio detecta tablas de una versión incompatible, se detiene y lo indica en los logs. No borres tablas ni ejecutes migraciones destructivas.
- La conexión usa TLS y se recicla cada pocos minutos porque TiDB Cloud cierra las conexiones inactivas.
- **Nunca** pegues la cadena de conexión en el chat, en el código ni en un commit: solo en el panel de Render. Si se expone, restablece la contraseña en TiDB Cloud.

## Importante

- **Seguridad:** solo entran las personas asignadas a la aplicación en Entra, y cada una hace lo que le permiten sus roles. No uses datos personales reales en las historias.
- **Un solo servidor:** el servicio está pensado para una sola instancia (los flujos activos viven en memoria y se guardan en la base cada vez que esperan a una persona, así que un reinicio no los pierde). No lo escales a varias instancias.
- **Rotación:** rota las claves de Azure (OpenAI, AI Search, Storage), el secreto de Entra y la contraseña de la base cuando alguien deje el equipo o si alguna se expuso; desactiva su usuario en Seguridad › Usuarios.
- `/healthz` responde con una comprobación local mínima. `/api/analista/health` revisa la configuración del modelo (sin llamarlo, para no gastar tokens), el prompt y el registro MCP de cada agente.
- El entrypoint inicia Uvicorn con `--workers 1`. Con `ANALISTA_MCP_TRANSPORTE=stdio`, cada consulta abre su servidor MCP como proceso aparte; por eso en Render se usa `memoria`.

Para las pruebas de PowerShell, consulta [la guía de arranque y pruebas](docs/GUIA-PRUEBAS-ARRANQUE-POWERSHELL.md).
