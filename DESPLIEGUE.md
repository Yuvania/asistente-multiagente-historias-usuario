# Despliegue en Render

La aplicación completa (interfaz, backend del Agente Analista y OpenCode Server) se publica como **un solo servicio con un solo URL**. Cada cambio que se une a `main` se despliega solo. Para trabajar los cambios sigues usando tu entorno local.

El Blueprint mantiene un único Web Service Docker. La imagen incluye React compilado, FastAPI y OpenCode; FastAPI mantiene un worker, usa el `DATABASE_URL` de TiDB y conserva la autenticación Basic existente. `/healthz` es el health check ligero de Render y queda exento de autenticación. Esta configuración no crea servicios ni modifica credenciales.

**Alcance verificado:** el servicio despliega los cuatro agentes del flujo de HU (Analista, Asesor Técnico, Redactor-Revisor y Gestor de Cambios) orquestados con LangGraph, más el Agente de Pruebas (que trabaja en GitHub Actions al diagnosticar pruebas fallidas), con pausas para las decisiones humanas guardadas en la base de datos, conocimiento en Pinecone (con copia local de respaldo) y un servidor MCP de solo lectura por agente. El health detallado `/api/analista/health` verifica OpenCode, el prompt y que cada servidor MCP exponga exactamente las herramientas de su agente.

## Flujo de trabajo

1. Trabajas en local: `npm run iniciar` (igual que hoy, con tu `.env`).
2. Subes una rama y abres un PR en GitHub.
3. Al unir el PR a `main`, Render construye la imagen y publica la nueva versión sin intervención.
4. El equipo entra por el URL de Render con el usuario y la clave compartidos.

## Primera vez

1. En Render: **New → Blueprint** y selecciona el repositorio `Yuvania/historias-de-usuario-cenfotec-proyecto`. Render lee `render.yaml`.
2. Completa los valores que se piden (no se guardan en el repositorio):

| Variable | Qué es |
|---|---|
| `OPENCODE_API_KEY` | Clave del plan OpenCode Go (la misma que usas en local, pero crea una **nueva** para el servidor). |
| `ACCESO_USUARIO` / `ACCESO_CLAVE` | Usuario y contraseña del **administrador inicial**. Con ellas se activa el inicio de sesión por usuario: en una base nueva se crean los roles iniciales y este administrador, que luego crea a los demás usuarios en Mantenimiento. Usa una clave larga. |
| `TEAMS_WEBHOOK_URL` (opcional) | URL del flujo de Teams que recibe el aviso «Historia lista para su aprobación». Sin ella no se envía nada a Teams (las Notificaciones de la aplicación funcionan igual). Ver «Aviso por Teams al Product Owner». |
| `APP_URL` (opcional) | Dirección pública de la aplicación para el enlace del aviso. En Render se usa `RENDER_EXTERNAL_URL` si falta. |
| `FLUJOS_SIMULTANEOS` (opcional) | Cuántos flujos de agentes trabajan a la vez en segundo plano (2 por defecto, máximo 10); los demás esperan en cola y ven su puesto. |
| `SESION_SECRETO` | Secreto para firmar las sesiones, **distinto de `ACCESO_CLAVE`**. Se genera con `python -c "import secrets; print(secrets.token_urlsafe(48))"` y no se pega en ningún chat. Si falta, se usa `ACCESO_CLAVE` y el registro lo advierte (`sesion_secreto_faltante`); al cambiarlo, todos vuelven a ingresar una vez. |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` | Opcionales. Déjalas vacías si no usas Langfuse en el servidor. |
| `AUTENTICACION` (opcional) | `local` (predeterminado: usuario y contraseña de la aplicación) o `entra` (Microsoft Entra ID). Ver «Inicio de sesión con Microsoft». |
| `ENTRA_TENANT_ID` / `ENTRA_CLIENT_ID` / `ENTRA_CLIENT_SECRET` | Con `AUTENTICACION=entra`: el Id. de directorio, el Id. de aplicación y el secreto del registro de la aplicación en Entra ID. Si falta alguna, el servicio no inicia. |
| `ENTRA_ADMIN_INICIAL_OID` | Con `AUTENTICACION=entra`: el Id. de objeto (en Entra) de la persona que, al entrar por primera vez, recibe el rol Administrador. |
| `GITHUB_PRUEBAS_TOKEN` (opcional) | Token *fine-grained* de GitHub con **Actions: Read and write** solo sobre el repositorio que despliega Render. Conecta Mantenimiento › Pruebas automatizadas con GitHub Actions. Para cambiar de repositorio se cambia solo este token. Ver [docs/pruebas-automatizadas.md](docs/pruebas-automatizadas.md). |

3. Ya vienen definidas en `render.yaml`: `ANALISTA_PUBLICO=1` (obliga a tener usuario y clave; si faltan, el servicio no inicia), `OPENCODE_PROVIDER_ID`, `OPENCODE_MODEL_ID` y `OPENCODE_SERVER_PASSWORD` (la genera Render).
4. Espera el primer despliegue (varios minutos) y abre el URL `https://<nombre>.onrender.com`. El navegador pedirá el usuario y la clave.
5. Verifica el agente con `https://<nombre>.onrender.com/api/analista/health` (con las mismas credenciales) y crea una historia de prueba.

## Inicio de sesión con Microsoft (Entra ID)

Entra ID dice **quién** es la persona (contraseña, verificación en dos pasos, bajas); la aplicación sigue decidiendo **qué puede hacer** (Seguridad › Usuarios y Roles y acciones). No exige alojar la aplicación en Azure.

- **Cómo funciona:** el botón «Iniciar sesión con Microsoft» lleva a `/api/analista/sesion/entrar`, que redirige a Microsoft (flujo de código con PKCE, con MSAL Python en el backend). Microsoft vuelve a `/api/analista/sesion/callback`; el backend valida el estado, el nonce, la audiencia, el emisor y que la persona sea del directorio, y deja la sesión en una cookie `HttpOnly`, `Secure` y `SameSite=Lax` (el navegador nunca ve un token de Microsoft ni de la aplicación). Lo que cambia datos exige además el encabezado `X-Historias-Solicitud`, que otro sitio no puede poner.
- **Primer ingreso:** la persona se crea **sin roles**; quien administra se los asigna en Seguridad › Usuarios. La persona de `ENTRA_ADMIN_INICIAL_OID` entra como Administrador.
- **Contraseñas locales:** con `AUTENTICACION=entra` no se aceptan (ni para entrar ni para crear o cambiar usuarios).
- **Cerrar sesión:** invalida todas las sesiones de la persona en la aplicación y cierra también la de Microsoft; Microsoft vuelve por la misma dirección de regreso (no hace falta registrar otra).
- **Registro de la aplicación en Entra:** plataforma *Web*, URI de redirección `https://<servicio>.onrender.com/api/analista/sesion/callback` (y las de `localhost` para desarrollo), permiso `User.Read` y, en la aplicación empresarial, «¿Asignación requerida?» = Sí con las personas asignadas. El secreto de cliente vence: se rota en Entra y en Render antes de la fecha. En el directorio de una organización, el administrador de Entra registra la aplicación (mejor con certificado que con secreto); aquí solo cambian las variables.
- **La dirección pública** sale de `RENDER_EXTERNAL_URL` (Render la pone sola) o de `ENTRA_URL_BASE`.
- **Desarrollo y CI:** siguen en modo local (sin `AUTENTICACION`). Contra producción solo corre la prueba rápida sin sesión.

## Variables de entorno

Se cambian en el panel de Render (**Environment**); al guardar, Render reinicia el servicio.

| Variable | Obligatoria | Uso |
|---|---|---|
| `ANALISTA_PUBLICO` | Sí en Render | Con `1` exige usuario y clave de acceso. |
| `ACCESO_USUARIO`, `ACCESO_CLAVE` | Sí en Render | Administrador inicial y activación de la seguridad por usuario. |
| `MOTOR_MODELO` | No | `opencode` (por defecto) o `azure` (directo a Azure OpenAI, sin OpenCode). Ver [Modelo en Azure OpenAI](#modelo-en-azure-openai). |
| `AZURE_OPENAI_MODELO`, `AZURE_OPENAI_MODELO_LIVIANO`, `AZURE_OPENAI_AUTENTICACION` | Con `MOTOR_MODELO=azure` | Despliegues principal y liviano, y forma de autenticarse (`clave`, `entra` o `identidad`). |
| `OPENCODE_SERVER_PASSWORD` | Con OpenCode | Clave interna entre el backend y OpenCode (la genera Render). |
| `OPENCODE_API_KEY` | Con OpenCode Go | Credencial de OpenCode Go. Con Azure OpenAI no hace falta: se usa `AZURE_OPENAI_API_KEY`. |
| `OPENCODE_PROVIDER_ID`, `OPENCODE_MODEL_ID` | Sí | Modelo a usar: `opencode-go` / `glm-5.3`, o `azure` / el nombre del despliegue de Azure OpenAI (ver [Modelo en Azure OpenAI](#modelo-en-azure-openai)). |
| `MODELO_PRECIO_USD` | No | Precio por millón de tokens, en JSON por modelo, para un modelo cuyo precio OpenCode no conoce. Ejemplo: `{"gpt-5-mini": {"input": 0.25, "output": 2.0, "cache": {"read": 0.025}}}`. Sin precio, el costo queda en 0 y los topes no cuentan. |
| `OPENCODE_MODELO_LIVIANO_ID` | No | Model router: modelo liviano del plan Go para el Asesor Técnico, el Gestor de Cambios y el Agente de Pruebas. Si falla, el turno se repite con `OPENCODE_MODEL_ID`. Vacío: todos usan el principal. |
| `PRESUPUESTO_HISTORIA_USD` | No | Tope de gasto por creación o cambio de una HU (0,50 por defecto; `0` lo desactiva). Al llegar, el flujo se detiene y pasa a una persona. |
| `PRESUPUESTO_MENSUAL_USD` | No | Tope de gasto del mes calendario (60 por defecto, el uso mensual de OpenCode Go; `0` lo desactiva). |
| `DATABASE_URL` | Sí en Render | Cadena de conexión de la base MySQL compatible (TiDB Cloud Starter). Sin ella se usa un SQLite local que **se pierde** en cada despliegue. |
| `DATABASE_SSL` | No | Con `0` desactiva TLS hacia la base (solo para una base local); por defecto está activo. |
| `ANALISTA_REPO_DB` | No | Ruta del SQLite local cuando no hay `DATABASE_URL` (desarrollo). |
| `LANGFUSE_*` | No | Trazas en Langfuse: cada historia es una sesión con su costo. La pantalla Mantenimiento › Observabilidad funciona sin Langfuse. |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | No | Trazas en Azure Application Insights (cadena de conexión del recurso). Puede convivir con Langfuse o reemplazarlo. Ver [Observabilidad en Application Insights](#observabilidad-en-application-insights). |
| `ALMACENAMIENTO_ENDPOINT`, `ALMACENAMIENTO_BUCKET`, `ALMACENAMIENTO_KEY_ID`, `ALMACENAMIENTO_KEY` | No | Dónde se guardan la HU firmada y las adendas: un almacenamiento compatible con S3. Hoy es **Backblaze B2** (gratis y sin tarjeta: 10 GB; sin tarjeta, los topes quedan en $0 y no puede haber cobro): bucket privado con cifrado y una llave de aplicación de lectura y escritura solo sobre ese bucket. Para pasar a Cloudflare R2 o Amazon S3 se cambian solo estos valores. Sin ellas, la pestaña Documentos lo explica y no deja adjuntar. |
| `ALMACENAMIENTO_PROVEEDOR` | No | `b2` (por defecto) o `azure`. Ver [Documentos en Azure Blob Storage](#documentos-en-azure-blob-storage). |
| `AZURE_STORAGE_ACCOUNT`, `AZURE_STORAGE_KEY` | Con `azure` | Nombre de la cuenta de almacenamiento y una de sus claves de acceso (key1). |
| `AZURE_STORAGE_CONTAINER` | No | Contenedor privado de los documentos (`documentos-hu`). Si no existe, se crea solo al subir el primer archivo. |
| `DOCUMENTO_TAMANO_MAXIMO_MB` | No | Tamaño máximo de cada documento adjunto (10 por defecto). Solo PDF, Word (.docx) y Excel (.xlsx), sin macros. |
| `VITE_ANIO`, `VITE_VERSION` | No | Año y versión del pie de página: «HISTORIAS DE USUARIO ® Derechos Reservados *año* - V.*versión*». Son de **compilación**: al cambiarlos Render vuelve a construir la imagen. Por defecto: año actual y `1.0.0`. |
| `VITE_PREFIJO_HU` | No | Prefijo del número de la HU. Es de **compilación**: si lo cambias, hay que volver a desplegar. |
| `PINECONE_API_KEY` | No | Clave de Pinecone para el RAG. Sin ella (o si Pinecone falla) las herramientas usan la copia local y lo indican con `status=degraded`. Los demás `PINECONE_*` vienen en `render.yaml`. |
| `ASESOR_REPOSITORIO_URL` | No | Repositorio de código que revisa el Asesor Técnico (https, público, **sin credenciales en la URL**). Vacío: usa `ejemplos/matricula_demo`. |
| `ASESOR_REPOSITORIO_RAMA` | No | Rama de ese repositorio (por defecto `main`). |
| `ANALISTA_MCP_TRANSPORTE` | No | `memoria` (recomendado en Render: mismo protocolo MCP, mismo proceso, sin arrancar un proceso por consulta) o `stdio` (cada servidor MCP en su propio proceso; predeterminado en local). |
| `ANALISTA_TURN_TIMEOUT_SECONDS` | No | Tiempo máximo por agente, en segundos (90 por defecto; 300 en `render.yaml`, el máximo, porque con `glm-5.3` el Analista llegó a agotar 180). |
| `PINECONE_SINCRONIZACION_AUTOMATICA` | No | `1` (por defecto): carga automática del conocimiento (en Pinecone o en Azure). `0`: solo carga manual. |
| `BUSCADOR_CONOCIMIENTO` | No | `pinecone` (por defecto) o `azure`. Ver [Conocimiento en Azure](#conocimiento-en-azure-ai-search--azure-openai). |
| `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_API_KEY` | Con `azure` | URL del servicio de Azure AI Search (`https://<nombre>.search.windows.net`) y su clave de administración. |
| `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY` | Con `azure` | URL del recurso de Azure OpenAI (`https://<nombre>.openai.azure.com`) y su clave. |
| `AZURE_SEARCH_INDEX`, `AZURE_OPENAI_EMBEDDING_DEPLOYMENT`, `AZURE_OPENAI_EMBEDDING_DIMENSION` | No | Índice (`historias-usuario`), nombre del despliegue de embeddings (`text-embedding-3-small`) y dimensión (`1024`). Vienen en `render.yaml`. |
| `GITHUB_PRUEBAS_TOKEN` | No | Token de GitHub para Mantenimiento › Pruebas automatizadas (Actions: Read and write). Sin él, el tablero explica qué falta y no ejecuta. |
| `GITHUB_PRUEBAS_REPOSITORIO`, `GITHUB_PRUEBAS_RAMA` | No | Solo fuera de Render (`dueño/repositorio` y rama). En Render salen solos de `RENDER_GIT_REPO_SLUG` y `RENDER_GIT_BRANCH`. |
| `ANALISTA_UMBRAL_SIMILITUD_VACIO` | No | Similitud (0 a 1, `0.9` por defecto) a partir de la cual un vacío se considera el mismo tema que una pregunta ya respondida: no se le vuelve a preguntar a Negocio y pasa como supuesto a validar por el PO. |

## Pruebas automatizadas (GitHub Actions)

**Mantenimiento › Pruebas automatizadas** arranca el workflow `.github/workflows/pruebas-e2e.yml` del mismo repositorio que despliega Render. Las pruebas corren en GitHub (no le quitan memoria al servicio) y las evidencias quedan ahí. Solo hace falta `GITHUB_PRUEBAS_TOKEN` (contra producción solo corre la prueba rápida sin sesión, que no usa usuarios de QA); y para que el Agente de Pruebas explique los fallos, el secret `OPENCODE_API_KEY` en GitHub (una clave nueva, solo para esto). Paso a paso: [docs/pruebas-automatizadas.md](docs/pruebas-automatizadas.md).

## Con Docker en cualquier computadora

`docker-compose.yml` levanta la misma imagen de Render: `docker compose up --build` y se abre `http://localhost:10000`. Las variables van en `.env.docker` (plantilla: `.env.docker.example`; no se versiona). Ver el README, sección «Ejecución con Docker».

## Aviso por Teams al Product Owner

Está preparado pero apagado: sin `TEAMS_WEBHOOK_URL` no se envía nada. Para activarlo más adelante:

Cuando una historia queda lista para aprobar, la aplicación envía una tarjeta a Teams con el título, quién la creó y el enlace para decidir.

1. En Teams, abra la app **Workflows** y cree un flujo con la plantilla «Post to a chat when a webhook request is received» (o a un canal).
2. Elija el chat con el Product Owner (o el canal del equipo) y guarde. Copie la URL que muestra el flujo.
3. En Render, agregue la variable `TEAMS_WEBHOOK_URL` con esa URL. No se versiona: contiene la firma del flujo.

Los flujos de Teams no muestran botones en la tarjeta, por eso el enlace también va como texto.

## Base de datos gratuita (TiDB Cloud Starter)

Las historias, el Repositorio de HU y las lecciones aprendidas se guardan en una base MySQL compatible, así que **no se pierden** al reiniciar o redesplegar en Render y se comparten entre dispositivos.

1. Crea una cuenta en TiDB Cloud y un **Starter cluster** gratuito (elige una región cercana a la del servicio en Render).
2. En el cluster pulsa **Connect**, elige el conector **PyMySQL** y genera la contraseña. Copia los datos de conexión (host, puerto, usuario, contraseña y base).
3. Arma la URL así: `mysql+pymysql://USUARIO:CLAVE@HOST:4000/BASE` (si la clave tiene caracteres especiales como `@`, `/` o `:`, codifícalos, por ejemplo `@` → `%40`).
4. En Render, **Environment → Add Environment Variable**: `DATABASE_URL` con esa URL. Guarda; Render reinicia el servicio.
5. Verifica con `/api/analista/health` y crea una historia. Al entrar desde otro navegador o dispositivo debe aparecer la misma.

Notas:

- Las tablas se crean solas al iniciar; no hay que ejecutar scripts.
- **Identificadores:** cada registro tiene un `id` GUID aleatorio (llave primaria y relaciones entre tablas) y, aparte, un `codigo` legible para las personas: `HU-CODIGO-001` en las historias y `LEC-001` en las lecciones. El GUID nunca se usa como código.
- **Esquema anterior:** si el servicio detecta tablas de una versión incompatible (por ejemplo, IDs numéricos), se detiene y lo indica en los logs. No borres tablas ni ejecutes migraciones destructivas. Detén el despliegue, conserva una copia de seguridad y prepara una migración no destructiva revisada antes de cambiar el esquema. Esta revisión no incluye una migración automática de esquemas antiguos.
- La conexión usa TLS y se recicla cada pocos minutos porque TiDB Cloud cierra las conexiones inactivas.
- El plan Starter tiene una cuota mensual gratuita; si se agota, la base deja de aceptar conexiones hasta el mes siguiente o hasta subir de plan.
- **Nunca** pegues la cadena de conexión en el chat, en el código ni en un commit: solo en el panel de Render. Si se expone, restablece la contraseña en TiDB Cloud.
- La base es la única fuente de verdad: lo que un navegador tenga guardado de versiones anteriores se reemplaza por lo que haya en la base.

## Plan gratuito (prueba) y paso a datos permanentes

Por defecto el Blueprint usa el plan `free`, sin tarjeta de crédito, para comprobar que todo arranca. Límites:

- **Sin disco persistente:** los archivos locales se borran en cada despliegue o reinicio; por eso los datos van a la base de datos externa (`DATABASE_URL`).
- **Se duerme sin uso:** tras unos 15 minutos sin visitas el servicio se detiene y la primera visita siguiente tarda aproximadamente un minuto en responder.
- **Memoria limitada (512 MB):** el servicio ejecuta el backend y OpenCode juntos. Si Render lo reinicia por falta de memoria (aparece en los logs), hay que pasar al plan `starter`.

Para usarlo en serio: en `render.yaml` cambie `plan: free` por `plan: starter`, descomente el bloque `disk` y una el cambio a `main`. Render pedirá tarjeta y desde entonces los archivos locales también se conservan entre despliegues.

## Importante

- **Seguridad:** quien entre al URL consume la cuota de tu plan de OpenCode. Por eso el acceso con clave es obligatorio y no se debe compartir el URL con la clave fuera del equipo. No uses datos personales reales en las historias.
- **Un solo servidor:** el servicio está pensado para una sola instancia (las conversaciones del agente y los flujos activos viven en memoria; los flujos se guardan en la base de datos cada vez que esperan a una persona, así que un reinicio no los pierde). No lo escales a varias instancias.
- **Credenciales del modelo:** el contenedor escribe `OPENCODE_API_KEY` en el archivo de credenciales de OpenCode al arrancar. Si el endpoint `/api/analista/health` indica que el modelo no está disponible, revisa que la clave sea válida y el plan esté activo.
- **Rotación:** cambia `OPENCODE_API_KEY` desde el panel cuando alguien deje el equipo, y desactiva su usuario en Mantenimiento.
- **Datos compartidos:** las historias y el Repositorio de HU viven en la base de datos. El navegador solo conserva una copia local (caché) que se actualiza al abrir la aplicación y al volver a ella; sin conexión se puede leer, pero los cambios se envían cuando el servicio responde.

## Conocimiento en Azure (AI Search + Azure OpenAI)

La rama `main-azure` permite guardar el conocimiento en Azure AI Search (en la calculadora de precios aparece como «Foundry IQ») con embeddings de Azure OpenAI, en lugar de Pinecone. Se elige con `BUSCADOR_CONOCIMIENTO`; con `pinecone` (por defecto) todo sigue igual.

1. **Azure AI Search:** en portal.azure.com crea un servicio «AI Search». Nivel **Gratis** para probar (50 MB, 10.000 documentos, 3 índices, sin SLA; Microsoft puede borrarlo tras mucha inactividad) o **Basic** (≈ 74 US$/mes; no se puede pausar: para dejar de pagar hay que borrarlo). Copia la URL y, en *Claves*, la clave de administración.
2. **Azure OpenAI:** crea un recurso de Azure OpenAI (o de Microsoft Foundry) y despliega el modelo **text-embedding-3-small** con el nombre `text-embedding-3-small`. Copia la URL y la clave. Costo: ≈ 0,02 US$ por millón de tokens; recargar todo el conocimiento cuesta centavos.
3. **Presupuesto:** en *Administración de costos › Presupuestos* crea una alerta (por ejemplo 5 US$) antes de usarlo.
4. **Render:** completa `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_API_KEY`, `AZURE_OPENAI_ENDPOINT` y `AZURE_OPENAI_API_KEY`, y cambia `BUSCADOR_CONOCIMIENTO` a `azure`. Al reiniciar, la carga automática crea el índice y carga todas las fuentes (en los logs: `Conocimiento (Azure AI Search): {...}`). Las búsquedas son híbridas: palabras y significado.
5. **Volver atrás:** `BUSCADOR_CONOCIMIENTO=pinecone`. Pinecone no se toca mientras se usa Azure.

AI Search no tiene namespaces: cada documento lleva un campo `namespace` y toda consulta filtra por él. El código está en `agentes/conocimiento/azure_service.py` (API REST, sin SDK adicional) y la elección del proveedor en `agentes/conocimiento/proveedor.py`.

## Documentos en Azure Blob Storage

La HU firmada y las adendas pueden guardarse en Azure Blob Storage en lugar de Backblaze B2. Se elige con `ALMACENAMIENTO_PROVEEDOR`; con `b2` (por defecto) todo sigue igual.

1. **Directiva:** si la suscripción limita los tipos de recursos, permite `Microsoft.Storage/storageAccounts` (y, si la directiva los revisa, `Microsoft.Storage/storageAccounts/blobServices` y `.../blobServices/containers`).
2. **Cuenta de almacenamiento:** en portal.azure.com crea una «Cuenta de almacenamiento»: rendimiento **Estándar**, redundancia **LRS**, nivel de acceso **Frecuente (Hot)**, sin acceso anónimo a blobs. En *Protección de datos* activa el **versionado de blobs** y la **eliminación temporal de blobs** (7 días): así un archivo eliminado queda recuperable, como en B2. Costo: unos 0,018 US$ por GB al mes (los documentos pesan pocos MB: fracciones de centavo); las cuentas nuevas de Azure tienen 5 GB gratis durante 12 meses.
3. **Clave:** en la cuenta, *Seguridad y redes › Claves de acceso*: copia el nombre de la cuenta y la **key1**.
4. **Render:** `AZURE_STORAGE_ACCOUNT`, `AZURE_STORAGE_KEY` y `ALMACENAMIENTO_PROVEEDOR=azure`. No hace falta crear el contenedor: el backend crea `documentos-hu` (privado) con el primer archivo.
5. **Documentos anteriores:** si las variables de B2 siguen en Render, B2 queda como respaldo de lectura: un documento subido antes del cambio se lee de B2 y se copia a Azure la primera vez que se descarga. Al eliminar un documento se elimina en los dos.
6. **Volver atrás:** `ALMACENAMIENTO_PROVEEDOR=b2` (los documentos subidos mientras se usó Azure quedan solo en Azure).

El código está en `agentes/documentos/almacenamiento_azure_service.py` (API REST con firma «Shared Key», sin SDK adicional; la firma se verificó contra el SDK oficial).

## Observabilidad en Application Insights

Las trazas de los agentes pueden ir a Azure Application Insights, además de Langfuse o en su lugar. Solo viajan metadatos (ids, agente, etapa, estado, códigos de error, duración, tokens y costo), nunca el texto de la HU ni las respuestas del modelo.

1. **Directiva:** si la suscripción limita los tipos de recursos, permite `Microsoft.Insights/components` y `Microsoft.OperationalInsights/workspaces`.
2. **Recurso:** en portal.azure.com crea un «Application Insights» (modo basado en área de trabajo; se crea también un área de trabajo de Log Analytics). En el área de trabajo, *Uso y costos estimados › Límite diario*: pon un límite bajo (por ejemplo 0,1 GB/día). Costo: los primeros 5 GB al mes son gratis.
3. **Render:** copia la **Cadena de conexión** del recurso (Información general) en `APPLICATIONINSIGHTS_CONNECTION_STRING`. Para dejar solo Application Insights, borra `LANGFUSE_PUBLIC_KEY` y `LANGFUSE_SECRET_KEY`.
4. **Dónde mirar:** *Búsqueda de transacciones* (filtra por `session_Id` = id de la HU), *Mapa de aplicación*, *Rendimiento* (duración por agente y por herramienta MCP) y *Registros* (consultas KQL; por ejemplo, el costo por historia con `dependencies | where type == "LLM" | summarize sum(todouble(customMeasurements.costo_usd)) by session_Id`).
5. `/api/analista/health` muestra `checks.app_insights` (`ok`, `degraded` o `disabled`); el servicio está sano si al menos un destino de trazas funciona.

El envío es en segundo plano, por lotes cada 5 segundos y por la API de ingesta REST (sin SDK adicional): si Application Insights falla, los agentes siguen.

## Modelo en Azure OpenAI

Los agentes pueden usar un modelo de Azure OpenAI. Hay dos formas; la recomendada para una empresa es la **directa**.

**A. Directa (recomendada): `MOTOR_MODELO=azure`.** Los agentes hablan con Azure OpenAI sin intermediarios (`agentes/analista/core/azure_openai_service.py`, misma interfaz que el cliente de OpenCode). El contenedor no inicia OpenCode: una pieza menos que mantener y aprobar.

1. **Modelos disponibles:** en Cloud Shell, `az cognitiveservices account list-models -g <grupo> -n <recurso> --query "[?contains(name,'mini') || contains(name,'nano')].{modelo:name, version:version}" -o table`. Compara precios en la calculadora de Azure (Azure OpenAI › Modelos de lenguaje).
2. **Despliegues:** uno principal (Analista, Redactor-Revisor) y, si quieres, uno liviano (Asesor Técnico, Gestor de Cambios, Agente de Pruebas):
   `az cognitiveservices account deployment create -g <grupo> -n <recurso> --deployment-name <modelo> --model-name <modelo> --model-version <versión> --model-format OpenAI --sku-name GlobalStandard --sku-capacity 50`.
3. **Variables:**

   | Variable | Valor |
   |---|---|
   | `MOTOR_MODELO` | `azure` |
   | `AZURE_OPENAI_MODELO` | Nombre del despliegue principal |
   | `AZURE_OPENAI_MODELO_LIVIANO` | Nombre del despliegue liviano (vacío: todos usan el principal) |
   | `AZURE_OPENAI_ENDPOINT` | El mismo de los embeddings |
   | `AZURE_OPENAI_AUTENTICACION` | `clave` (por defecto, con `AZURE_OPENAI_API_KEY`), `entra` (sin clave de API: la aplicación de Entra ID de `ENTRA_*` pide un token; asignarle el rol **Cognitive Services OpenAI User** en el recurso) o `identidad` (*managed identity*, cuando la app corre en Azure; `AZURE_CLIENT_ID` para una identidad asignada por el usuario) |
   | `MODELO_PRECIO_USD` | Precios por millón de tokens de los dos modelos (ver la tabla de variables). **Necesario** para que los topes de gasto cuenten el costo real |

4. Usa la API v1 de Azure OpenAI (`/openai/v1/chat/completions`): no hay versión de API que mantener. El modelo no recibe herramientas: el MCP lo ejecuta el backend.

**B. A través de OpenCode: `MOTOR_MODELO=opencode`, `OPENCODE_PROVIDER_ID=azure`.** OpenCode sigue de intermediario con el proveedor `azure` (el nombre del despliegue debe ser igual al nombre del modelo; `OPENCODE_MODEL_ID` y `OPENCODE_MODELO_LIVIANO_ID` son esos nombres). El arranque escribe la credencial `azure` de OpenCode con `AZURE_OPENAI_API_KEY` y deduce `AZURE_RESOURCE_NAME` del endpoint.

**En los dos casos:** `PRESUPUESTO_HISTORIA_USD` y `PRESUPUESTO_MENSUAL_USD` pasan a ser **dólares reales**; pon además un presupuesto con alerta en Azure (Administración de costos). `/api/analista/health` muestra el proveedor y el modelo (`checks.opencode`; con el motor `azure` no llama al modelo y avisa si falta el precio). **Volver atrás:** `MOTOR_MODELO=opencode` con `OPENCODE_PROVIDER_ID=opencode-go`.

**Comparar con OpenCode Go:** correr la misma HU de prueba con cada modelo y comparar en Mantenimiento › Consumo del modelo y Observabilidad (costo, tokens, tiempo por agente, fallos), en la bitácora de la HU (rondas de preguntas a Negocio, confianza de cada agente) y la calidad de la HU final según el Product Owner.

## Ingesta, salud y memoria

- **Carga automática del conocimiento** (con `PINECONE_API_KEY`, o con las claves de Azure si `BUSCADOR_CONOCIMIENTO=azure`): al arrancar, en segundo plano, el backend descarga el repositorio del Asesor, crea el índice si falta y carga solo las fuentes que cambiaron o que están vacías (guarda una huella por fuente en la tabla `sincronizacion_conocimiento`). Al aprobar, editar o eliminar una HU, o al aprobar una lección, recarga la fuente `repositorio`. Mientras dura la carga inicial, las búsquedas usan la copia local (`status=degraded`, `KNOWLEDGE_SYNC_IN_PROGRESS`). En los logs aparece `Conocimiento (Pinecone): {...}` (o `Conocimiento (Azure AI Search): {...}`) con el resultado por fuente. La huella incluye el proveedor: al cambiar a Azure, todo se vuelve a cargar en el índice nuevo.
- Si la carga falla, el servicio sigue con la copia local y se reintenta en el siguiente arranque. Se puede desactivar con `PINECONE_SINCRONIZACION_AUTOMATICA=0` y cargar a mano con `python -m agentes.conocimiento.ingesta --fuente todas --crear-indice`.
- `/healthz` responde con una comprobación local mínima para el health check de Render. `/api/analista/health` hace diagnósticos adicionales contra OpenCode y el registro MCP del Analista; puede tardar más y requiere autenticación.
- El entrypoint inicia OpenCode y Uvicorn con `--workers 1`, requisito para conservar las conversaciones en memoria. Mantén una sola instancia.
- Con `ANALISTA_MCP_TRANSPORTE=stdio`, cada consulta de un agente abre su servidor MCP como proceso aparte (unos 90 MB y, con 0,1 CPU, unos 10 s de arranque). Por eso en Render se usa `memoria`.
- El plan Free actual asigna 512 MB por instancia ([planes de cómputo de Render](https://render.com/docs/compute-plans)); OpenCode y FastAPI comparten esa memoria. Esta revisión local no puede consultar las métricas del servicio Render: monitoréalas en el panel de Render durante cualquier prueba. Si hay reinicios por memoria, detén la prueba y evalúa el plan existente antes de volver a intentarlo. No añadas workers ni servicios.

Para las pruebas de PowerShell y los límites de validación actuales, consulta [la guía de arranque y pruebas](docs/GUIA-PRUEBAS-ARRANQUE-POWERSHELL.md).

## Que el modelo no cueste más que la suscripción

El plan OpenCode Go cuesta un monto fijo al mes e incluye un uso de US$12 cada 5 horas, US$30 por semana y US$60
por mes (en dólares equivalentes). Cuando se agota, **Go bloquea las solicitudes**, salvo que esté encendida la opción
«Use balance», que sigue cobrando del saldo de Zen. Para no pagar nada extra:

1. En la consola de OpenCode, deje **apagado «Use balance»** y **no cargue créditos en Zen**.
2. Deshabilite los modelos de Zen que son de pago y use solo el proveedor `opencode-go`.
3. La aplicación agrega una segunda barrera: `PRESUPUESTO_MENSUAL_USD` y `PRESUPUESTO_HISTORIA_USD` detienen a los
   agentes antes de llegar al límite y lo muestran en Mantenimiento › Observabilidad.

