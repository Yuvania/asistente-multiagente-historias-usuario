# Arquitectura del proyecto

Este documento explica cómo está organizado el sistema y cómo se hace cada tipo de cambio sin romper la estructura. Lo leen las personas y también las herramientas de IA que trabajan en el repositorio (ver las skills en `.agents/skills` y `.claude/skills`).

## Principios

1. **Lo que cambia seguido se declara; el código genérico lo lee.** Agentes, pantallas e intervenciones humanas se agregan con una declaración en un registro, no editando código repartido en varios archivos.
2. **Una carpeta por agente.** Todo lo de un agente (definición, prompt, servidor MCP e implementación) vive junto.
3. **Capas con responsabilidades separadas.** Interfaz, orquestación, agentes, herramientas y datos no se mezclan.
4. **Contratos tipados.** Toda entrada y salida entre capas y agentes es un modelo Pydantic (backend) o un objeto validado (frontend). Un agente no puede devolver algo que no cumpla su contrato.
5. **Barandas automáticas.** Las pruebas de `agentes/analista/tests/unit/test_estructura_proyecto.py` verifican que la estructura se cumpla. Si fallan, se completa lo que falta; no se relajan.
6. **Mínimo privilegio.** Cada agente solo ve sus herramientas MCP y sus namespaces de conocimiento; ningún agente aprueba historias.

## Capas

```
Interfaz (React)            src/
  └─ registro de pantallas  src/config/rutas.jsx
  └─ intervenciones humanas src/flujo/interrupciones.jsx
        │ HTTP (FastAPI)
API                          agentes/analista/api/
        │
Orquestación (LangGraph)     agentes/analista/core/workflow_graph.py (flujo como tabla de pasos)
                             agentes/analista/core/flujo.py (arma y valida el grafo)
        │
Equipo de agentes            agentes/equipo/<agente>/
  └─ clase base              agentes/equipo/agente_modelo_service.py (modelo: Azure OpenAI)
        │ MCP (solo lectura)
Herramientas                 agentes/analista/mcp/
        │
Conocimiento y datos         agentes/conocimiento/ (RAG: Azure AI Search)
                             agentes/analista/memory/ (base de datos)
```

## Antes y ahora (paso a Azure)

| Para qué | Antes | Ahora | Dónde está en el código |
|---|---|---|---|
| Conocimiento (RAG) | Pinecone | Azure AI Search, búsqueda híbrida con embeddings de Azure OpenAI | `agentes/conocimiento/azure_service.py` |
| Documentos de la HU | Backblaze B2 (API S3) | Azure Blob Storage | `agentes/documentos/almacenamiento_azure_service.py` |
| Trazas | Langfuse | Azure Application Insights | `agentes/analista/core/app_insights_service.py` |
| Modelo de lenguaje | OpenCode Server con OpenCode Go (GLM) | Azure OpenAI directo (API v1) | `agentes/analista/core/azure_openai_service.py` |
| Inicio de sesión | Usuario y contraseña de la aplicación | Microsoft Entra ID | `agentes/seguridad/entra_service.py` |

Los interruptores de transición (`MOTOR_MODELO`, `BUSCADOR_CONOCIMIENTO`, `ALMACENAMIENTO_PROVEEDOR`) y el código de
los servicios anteriores se quitaron: Azure es el único camino.

## Backend: el equipo de agentes

```
agentes/equipo/
  contrato.py                     DefinicionAgente: la declaración de un agente
  __init__.py                     descubre las carpetas del equipo (no se edita)
  agente_modelo_service.py        clase base con el ciclo modelo + MCP + corrección (Template Method)
  <agente>/
    definicion.py                 DEFINICION = DefinicionAgente(...)
    prompt.md                     instrucciones del agente, con «**Versión editorial:** X.Y.Z»
    servidor_mcp.py               igual en todas las carpetas; no se edita
    <agente>_service.py           implementación: clase <Nombre>Service
```

De la definición salen solos: el identificador `AgentId`, las herramientas MCP permitidas, los namespaces y tipos de fuente que puede leer, las rondas de consulta, si puede consultar al Asesor y su servidor MCP.

La clase base `AgenteModeloService` hace el ciclo común: abre el cliente del modelo (`AzureOpenAIService`, directo a Azure OpenAI; el modelo no recibe herramientas), verifica el agente, planifica y consulta por MCP, envía el mensaje final, interpreta la salida y pide una corrección si no cumple el contrato. Cada servicio solo aporta su tarea, su contexto, cómo armar el mensaje y cómo interpretar la salida.

**Agente de Pruebas (`probador`).** No está en el flujo de HU: diagnostica las pruebas de Playwright que fallan, dentro de GitHub Actions (`agentes/pruebas/diagnosticar.py`). Hereda de la misma clase base, pero en vez de la base de conocimiento usa un navegador por Playwright MCP (`consulta_propia`): su servidor MCP propio no tiene herramientas y la lista de herramientas del navegador permitidas, con la dirección de la aplicación de prueba, la controla `agentes/pruebas/navegador_playwright_service.py`. Ver `docs/pruebas-automatizadas.md`.

## Orquestación: el flujo como tabla

El grafo de LangGraph no se arma con llamadas sueltas: se declara como una lista de `Paso(nombre, nodo, siguiente, descripción)`, donde `siguiente` es un paso fijo, `FIN` o una `Ruta` que decide según el estado. `construir_flujo` (en `agentes/analista/core/flujo.py`) valida la tabla antes de compilar: pasos repetidos, destinos inexistentes o pasos a los que nunca se llega detienen el arranque con un mensaje claro.

**Analista y Asesor en equipo.** Después del primer análisis del Analista, el Asesor Técnico revisa el sistema (con los temas que el Analista le pasa en `para_asesor`) y sus decisiones se suman a las preguntas del Analista en una sola ronda para Negocio (`business_wait`). Lo que solo se sabe revisando el código nunca se le pregunta a Negocio. Cada tema llega a Negocio **una sola vez**: el Asesor recibe las preguntas del Analista y no las repite (si lo hace con otras palabras, el backend descarta la decisión por similitud, `ASESOR_UMBRAL_SIMILITUD_DECISION`, 0,9), y el Analista recibe las decisiones que Negocio ya tomó para no volver a preguntarlas. La **planificación** (fecha de entrega, sprint, prioridad, responsables) no es parte de la HU: no se pregunta ni bloquea, y queda como nota «Planificación» en la bitácora.

## Frontend

```
src/
  config/rutas.jsx                registro único de pantallas: ruta + componente + menú
  flujo/interrupciones.jsx        tipo de intervención humana → formulario y respuesta
  components/HistoriaUsuario/crear/
    useCrearHistoria.js           controlador del asistente: estado, efectos y acciones
    AsistenteHistoriaContext.js   comparte el controlador con las vistas
    pasosAsistente.js             registro de pasos: indicador de pasos + vista de cada uno
    Paso<Nombre>Component.jsx     una vista por paso, sin estado propio del flujo
  components/<Funcionalidad>/     componentes por funcionalidad
  hooks/                          estado y lógica reutilizable
  services/                       llamadas a la API
  utils/                          lógica pura (sin React), probada por separado
  data/                           textos de la Ayuda
```

### Regla del menú: máximo 2 niveles

El menú tiene **como máximo dos niveles de profundidad**: grupo › opción, por ejemplo **Mantenimiento ›
Observabilidad**. No se agregan grupos dentro de grupos, submenús, opciones que abran otro menú ni migas de tres
partes, y los grupos no llevan títulos de sección: muestran sus opciones directamente. Hoy hay dos grupos:
**Seguridad** (Usuarios y Roles y acciones) y **Mantenimiento** (Pruebas automatizadas, Consumo del modelo,
Observabilidad). Una pantalla nueva va suelta (nivel 1) o dentro de un grupo (nivel 2); si un grupo crece, se crea
otro grupo del mismo nivel con un nombre que se reconozca, nunca un tercer nivel.

Esta regla vale para cualquier persona o herramienta de IA que cambie el proyecto. La protegen
`PROFUNDIDAD_MAXIMA_MENU` en `src/config/rutas.jsx` y la prueba «el menú no pasa de 2 niveles» de
`src/config/__tests__/rutas.test.jsx`: si falla, se corrige la pantalla, no la prueba.

## Cómo se hace cada cambio

| Cambio | Qué se toca |
|---|---|
| Pantalla nueva | Su componente + una entrada en `src/config/rutas.jsx` (con `menu` si va en el menú), sin pasar de 2 niveles de menú. |
| Agente nuevo | Carpeta `agentes/equipo/<id>/` con sus cuatro archivos, su `Paso` en la tabla del flujo (`workflow_graph.py`), su descripción en la Ayuda y su ficha en Ayuda › Gobernanza. Si pide una decisión humana, una entrada en `src/flujo/interrupciones.jsx`. |
| Paso nuevo en el asistente | Su vista `Paso<Nombre>Component.jsx` en `crear/`, una entrada en `pasosAsistente.js` y su valor en `PASO`; la lógica va en `useCrearHistoria.js`. |
| Herramienta MCP para un agente existente | Agregarla a `herramienta` (y su namespace a `fuente`) en la definición del agente. |
| Cambiar lo que dice un agente | Su `prompt.md`, subiendo la versión editorial. |
| Acción nueva (permiso) | Una línea en `agentes/seguridad/catalogo.py` (código, nombre y módulo) y su código en `src/config/acciones.js`; la ruta de la API declara `requiere_accion(ACCION.X)` y la pantalla o el botón lleva `accion`. Aparece sola en Mantenimiento. |
| Regla de negocio de un paso | El modelo Pydantic del contrato y el nodo del grafo; nunca en el prompt solamente. |
| Prueba de punta a punta | Un `e2e/<modulo>.spec.js` con la etiqueta de su suite (`tag: '@modulo'`), con la API simulada (`e2e/soporte/ambiente.js`). |
| Suite de pruebas nueva | Una línea en `agentes/pruebas/catalogo_pruebas.py` (con su opción del menú) y la misma opción en `inputs.alcance` de `.github/workflows/pruebas-e2e.yml`. Aparece sola en la pestaña Pruebas. Ver `docs/pruebas-automatizadas.md`. |

Las listas paso a paso están en las skills `agregar-agente` y `agregar-ruta`.

## Pensado para producción

- **Persistencia y reanudación:** cada pausa del flujo guarda un punto de control en la base de datos; se puede retomar otro día o tras un reinicio del servidor.
- **Observabilidad:** pantalla propia, Mantenimiento › Observabilidad (aparte del consumo): alertas con umbrales
  aprobados (historia que cuesta más de 2 veces el promedio de 30 días, paso de más de 3 minutos, agente con más de
  10 % de fallos en 24 h con mínimo 5 turnos, error de cuota en la última hora, costo estimado o sin precio, tope de
  gasto), latencia p50/p95/máxima por agente y por herramienta MCP (tabla `llamada_herramienta`) y el estado de cada
  traza. Con `APPLICATIONINSIGHTS_CONNECTION_STRING`, todo va a Azure Application Insights (`agentes/analista/core/app_insights_service.py`: turnos como *requests*, pasos y llamadas al modelo como *dependencies*, misma operación por flujo y sesión por HU). Registros
  estructurados sin contenido del modelo ni datos personales. Ver `docs/metricas.md`.
- **Tope de gasto (kill-switch financiero):** `PresupuestoService` revisa, antes de cada llamada al modelo
  (`AzureOpenAIService.submit_prompt`), lo gastado por el flujo (`PRESUPUESTO_HISTORIA_USD`) y por el mes
  (`PRESUPUESTO_MENSUAL_USD`). Si se pasó, la llamada no se hace: `PRESUPUESTO_AGOTADO`, sin reintentos, aviso
  «Falló un agente» y la persona termina la historia en modo manual (supervisión humana por excepción).
- **Model router:** cada agente declara `nivel_modelo` en su `definicion.py` (`liviano` o `principal`). Con
  `AZURE_OPENAI_MODELO_LIVIANO` configurado, los livianos usan ese modelo y, si fallan (salida inválida, modelo no
  disponible, cuota de ese modelo), el turno se repite una vez con el principal. El tope de gasto, la clave inválida
  y el tiempo agotado no se escalan.
- **Métricas de consumo:** `AzureOpenAIService` registra los tokens y el costo de cada respuesta (con el precio de `MODELO_PRECIO_USD`); `WorkflowRuntime` abre un contexto (flujo, HU, creación o cambio) que heredan todos los agentes, así que un agente nuevo queda medido sin escribir nada. Tabla `consumo_modelo`, pantalla Mantenimiento › Consumo del modelo y dependencias «LLM» en Application Insights. Ver `docs/metricas.md`.
- **Documentos de la HU** (`agentes/documentos/`): la HU firmada y sus adendas, en Azure Blob Storage (variables `AZURE_STORAGE_*`, contenedor privado). `DocumentoService` aplica las reglas: la firmada solo sobre una HU aprobada; una HU firmada queda cerrada (el servidor rechaza con `HU_FIRMADA` editarla, revisarla, pedirle un cambio, iniciar un flujo de cambio o eliminarla); la adenda solo sobre una firmada y con su lección aprendida obligatoria, que se registra como cambio «adenda» y entra aprobada al conocimiento de los agentes. Solo PDF, Word (.docx) y Excel (.xlsx), sin macros y de hasta 10 MB, revisando el contenido real del archivo; cada documento guarda su SHA-256, quién lo subió y, si se elimina, quién y cuándo. El navegador nunca habla con el almacenamiento: subir y descargar pasa por el backend, que valida la acción (`historia.documento_adjuntar`, `historia.documento_eliminar`). En pantalla, Detalle › Documentos.
- **Sistemas** (`agentes/sistemas/`): los sistemas que reciben HU (Mantenimiento › Sistemas, tablas `sistema`, `fuente_sistema` y `vector_texto`). Basta con el enlace del repositorio: no se preparan fuentes a mano para ningún sistema.
  - **Fuentes:** al crear un sistema se descarga su repositorio en `repositorio_sistema/<id>` (solo lectura) y `extraccion.py` genera glosario (tipos del dominio) y reglas (constantes con su valor). Quedan vigentes sin aprobación; con `sistema.fuente_aprobar` la persona agrega, edita o elimina (`POST/PUT/DELETE /sistemas/{id}/fuentes`). `origen`: `codigo` (generada) o `manual` (agregada o editada); la revisión automática actualiza solo lo de `codigo`, no duplica por nombre y no vuelve a crear lo eliminado. Los módulos no se copian a la base: el Asesor lee la documentación y el código.
  - **Lo que consultan los agentes** (`conocimiento_sistema.py`): `consultar_glosario`, `consultar_reglas_sistema` y `buscar_hu_similares` leen de la base solo lo del sistema de la HU (fuentes activas; HU aprobadas con `hu_aprobada.sistema_id`). Búsqueda por significado con embeddings de Azure OpenAI guardados en `vector_texto` con la huella del texto (se recalculan solo si el texto cambia); sin embeddings, por palabras. Lo confirmado por una persona se marca `confirmado_por_persona`.
  - **El sistema lo fija el backend:** la ruta que crea el flujo resuelve `sistema_id` (por el nombre del formulario o, en un cambio, por la HU aprobada) y lo guarda en el estado del grafo. Cada paso corre con `con_sistema(sistema_id)` (`contexto.py`) y `SesionMCP` lo agrega a cada consulta: el agente no lo elige ni puede pedir lo de otro sistema.
  - **Código del Asesor** (`codigo_sistema.py`): búsqueda literal, por palabras y lectura de archivos sobre la copia del repositorio del sistema. **Revisión automática para todos los sistemas:** al crear un sistema se lee su código; después `SistemaService.asegurar_codigo` lo vuelve a leer y pone al día las fuentes cuando pasaron `SISTEMA_REVISION_DIAS` (15) desde `sistema.revisado_en` (en la base, así no se pierde al redesplegar). Lo comprueba un hilo al arrancar y cada 6 horas (`iniciar_revision_periodica`) y también antes de los agentes de cada HU. Si falta la copia y no toca revisar, solo se descarga. No hay botón «Revisar el código». Sin copia, los agentes siguen y lo anotan como pendiente técnico. Ya no hay repositorio fijo (`ASESOR_REPOSITORIO_URL` se retiró). **Repositorios privados** (`conocimiento/credencial_repositorio.py`): una credencial de solo lectura por proveedor (Azure DevOps con la identidad de Entra ID o un PAT; GitHub con un token *fine-grained*), pasada a git como encabezado limitado al dominio por `GIT_CONFIG_*`, nunca en la URL ni en la línea de comandos. Si el repositorio rechaza la descarga, `sistema.aviso_codigo` guarda el motivo (sin URL), Sistemas lo muestra y Observabilidad levanta la alerta «sistema(s) sin acceso a su código»; se limpia solo cuando la siguiente lectura funciona. Guía: `docs/repositorios-privados.md`.
  - **HU duplicada:** compara solo con las HU aprobadas y en proceso (`workflow_guardado.sistema_id`) del mismo sistema.
  - **Lo común** (estándares de interfaz y de código, checklist y lecciones) sigue en `agentes/analista/fuentes/` y Azure AI Search. Matrícula Demo se carga leyendo su código como cualquier sistema; las HU aprobadas antes de guardar su sistema lo toman de su formulario al arrancar.
- **Seguridad:** identidad con Microsoft Entra ID (`AUTENTICACION=entra`, `agentes/seguridad/entra_service.py`) o usuario y contraseña locales (desarrollo y CI); usuarios con roles y roles con acciones (menú Seguridad), validados en cada ruta de la API. La sesión es una cookie `HttpOnly`/`Secure`/`SameSite=Lax` (con Microsoft) o un token firmado (local) que lleva la versión de sesión de la persona: cerrar sesión o cambiar la contraseña invalida los tokens anteriores. Con la cookie, lo que cambia datos exige el encabezado `X-Historias-Solicitud` (CSRF). El servidor decide el autor, las fechas y el estado «aprobada» de cada historia (`agentes/historias/campos_servidor.py`); aprueba solo quien tiene la acción `historia.aprobar` (también sus propias historias). Cabeceras de seguridad y CSP con la huella del único script en línea (`api/cabeceras.py`). Cada cambio en usuarios, roles y acciones queda en la tabla `bitacora_seguridad`. No tiene pantalla: se conserva como base para la auditoría (al estilo de la plataforma de referencia) que se montará más adelante. El modelo no recibe herramientas; herramientas MCP de solo lectura por rol, entradas tratadas como no confiables y aprobación siempre humana.
- **Configuración por entorno:** claves y URLs por variables de entorno; despliegue en contenedor (ver `DESPLIEGUE.md`).
- **Diseño:** marca «Ciruela corporativa» documentada en `docs/marca.md`; colores solo como variables de tema, dos familias tipográficas y una estructura que se adapta a web, tablet y móvil. Pruebas de estructura la protegen.
- **Calidad:** pruebas de backend, frontend y extremo a extremo en la integración continua, más las pruebas de estructura. Mantenimiento › Pruebas automatizadas ejecuta las de Playwright (web, tablet y móvil) en GitHub Actions a pedido, con evidencias en GitHub.
- **Portabilidad:** `docker-compose.yml` levanta la misma imagen de producción (Azure Container Apps) en cualquier computadora, y las pruebas en su propia imagen de Playwright.

## Agentes en segundo plano

La solicitud HTTP ya no espera minutos a los agentes. Con el encabezado `Prefer: respond-async` (RFC 7240), crear,
responder y reintentar un flujo responden **202 al instante** y los agentes trabajan aparte
(`core/segundo_plano.py`):

- **Cola**: como máximo `FLUJOS_SIMULTANEOS` flujos a la vez (2 por defecto); los demás esperan y ven su puesto.
- **Avance**: los agentes emiten eventos sin saber quién escucha (`core/avance.py`): qué agente empieza, qué fuentes
  consulta, si reintenta y cuándo termina. Solo nombres y cantidades, nunca lo que genera el modelo.
- **Seguir el avance**: `GET /api/workflows/{id}/avance` en JSON, o en vivo por SSE con `Accept: text/event-stream`
  (con latido cada 15 s para los proxies). Quien se conecta tarde recibe lo anterior. El navegador lo lee con
  `fetch` (para enviar la sesión) y, si la conexión se corta, consulta cada 2 s.
- **Al terminar**: el evento `fin` dice qué espera el flujo o el error ya traducido; `GET /api/workflows/{id}` da el
  resultado. Si nadie estaba mirando, a quien creó la historia le llega «Lista para continuar» en Notificaciones.
- **Sin el encabezado** todo responde como antes (la solicitud espera): las integraciones y pruebas existentes no
  cambian. La lista «En proceso» muestra los flujos que trabajan ahora y se actualiza sola.

Límite conocido: la cola y los eventos viven en la memoria del proceso (una sola réplica en Azure Container Apps). Para varias
instancias pasarían a un servicio compartido (cola en la base o Redis) junto con el estado de LangGraph; la API
no cambiaría.

## Resiliencia: saber cuándo dejar de insistir

- **Presupuesto de tokens por agente** (`core/presupuesto_evidencia.py`, `PRESUPUESTO_EVIDENCIA_TOKENS`, 12 000 por
  defecto): antes de enviar la evidencia al modelo se quitan los repetidos, se recorta parejo lo menos relevante y
  se marca lo recortado. Un fragmento de código largo se recorta, no se descarta.
- **Reintentos automáticos** (`core/reintento.py`): cada llamada del flujo a un agente pasa por `con_reintento`.
  Fallos pasajeros (`TURN_TIMEOUT`, `MODEL_SERVICE_UNAVAILABLE`): hasta 3 reintentos a los 2, 4 y 8 s, más un poco de
  azar. Cuota agotada: solo si vuelve en ≤ 60 s; si no, la API responde `MODEL_RATE_LIMITED` con `retry_at` y la
  pantalla dice a qué hora vuelve. Lo permanente (clave, modelo, formato) no se reintenta. No se empieza un
  reintento pasado `REINTENTO_TIEMPO_MAXIMO_SEGUNDOS` (240).
- **Aviso de fallo** (`core/aviso_fallo.py`): si el agente no termina, quien creó la historia recibe en
  Notificaciones «Falló un agente», con el agente y el motivo, sin detalles internos. No se repite mientras esté sin
  leer y se cierra solo cuando el flujo vuelve a avanzar.
- **Fiabilidad**: cada turno queda en `turno_agente` y se ve por agente en Mantenimiento › Consumo del modelo, y su latencia y alertas en Mantenimiento › Observabilidad.

## Escalado por baja confianza

`agentes/analista/core/confianza.py`. Cada agente devuelve `confianza` (0 a 1) y `motivo_confianza`; el umbral es
`umbral_confianza` en su `definicion.py` (0,8; 0,9 el Redactor-Revisor), configurable con
`CONFIANZA_UMBRAL_<AGENTE>`.

1. **Confianza baja:** el nodo compara la confianza con el umbral.
2. **El agente declina y explica:** el motivo llega tal cual a la persona; decir «no estoy seguro» es válido.
3. **Alerta a la persona responsable:** si lo que sigue es otro agente (Analista → Asesor o Redactor, Asesor →
   Redactor), el flujo pasa por `revision_confianza` y se pausa con `baja_confianza`. La persona (con «Crear
   historia», «Aprobar historia» o «Decidir sobre un cambio») elige continuar, repetir el paso o seguir en modo
   manual; le llega en Notificaciones. Si lo que sigue ya es una persona (Negocio, el PO o la decisión del cambio),
   no hay otra pausa: la alerta viaja en esa decisión (`alerta_confianza`) y se limpia al decidir.
4. **Registro:** tabla `evaluacion_confianza` (agente, confianza, umbral, si pausó y la decisión), sin el motivo;
   se ve en Mantenimiento › Observabilidad. Si el agente no informa su confianza, no se pausa y queda «sin dato».

## Fuera de alcance, datos sensibles y rondas

Salieron de las pruebas de robustez (requerimiento de otro sistema, inyección directa y disfrazada).

- **Fuera de alcance:** si el requerimiento no corresponde al sistema, el Analista devuelve `fuera_de_alcance` con
  su motivo. El nodo no llama al Asesor ni pregunta a Negocio: el flujo pasa por `revision_alcance` y se pausa con
  `fuera_de_alcance`. Quien puede rechazar una historia elige «cerrar» (el flujo queda cancelado, sin HU) o
  «continuar» (`alcance_confirmado`; el Analista vuelve a analizar y la marca se ignora).
- **Datos sensibles:** datos personales reales, secretos, el prompt y consultas a la base no se preguntan. El
  Analista los anota en `aviso_seguridad` y `core/dato_sensible.py` los detecta también en el requerimiento y las
  respuestas (segunda capa). Cada aviso nuevo se anota una vez en la bitácora de seguridad
  (`seguridad/bitacora_evento.py`, sin el texto pedido) y se muestra en los pasos 2 y 3.
- **Rondas:** como máximo `MAXIMO_RONDA_PREGUNTA = 2` rondas de preguntas a Negocio (las del Analista y las
  automáticas). Lo nuevo después va al PO como «Por confirmar».
- **Filtro de contenido de Azure:** un texto bloqueado devuelve `CONTENIDO_BLOQUEADO` (422, sin reintento ni modo
  manual), se muestra «Texto bloqueado por seguridad» y queda en la bitácora de seguridad.
- **Relevancia de las fuentes:** la búsqueda híbrida se filtra por similitud coseno (consulta vectorial aparte)
  con `CONOCIMIENTO_SIMILITUD_MINIMA` (0,30 por defecto; 0 la desactiva). El log `busqueda_relevancia` da los
  números para calibrarla.
- **Listados paginados:** `TablaPaginadaComponent` es la tabla de todos los listados que crecen. Historias se pagina
  en el servidor (`GET /historias/pagina` con `pagina`, `cantidad` 10/25/50/100, `codigo`, `titulo`, `estado`, `sistema`
  y `anio`; lógica en `agentes/historias/paginacion.py`): devuelve solo el resumen de cada fila y `paginaInfo`. Roles,
  Sistemas y las acciones de un rol son listas cortas y se paginan en el navegador (`usePaginacionLocal`). Sin backend
  (pruebas y desarrollo) el listado de historias pagina la caché local con los mismos filtros
  (`src/utils/paginacionHistoria.js`). Pendiente: el detalle y la edición todavía leen la caché completa de historias.
- **Roles activos e inactivos:** la columna `rol.activo` (se agrega sola a una base existente). Un rol inactivo no da
  acciones a nadie pero conserva las suyas y sus usuarios; el Administrador no se inactiva ni se elimina.
- **HU duplicada:** en el primer análisis, `core/hu_parecida.py` compara el requerimiento por embeddings con las
  últimas 100 HU aprobadas (título, requerimiento y «quiero»; una sola llamada). Si la más parecida supera
  `HU_PARECIDA_SIMILITUD_MINIMA` (0,80 por defecto), va en `analyst_response.hu_parecida` y el Paso 2 avisa, con
  enlaces para ver la HU o pedir un cambio. No bloquea y se busca una sola vez. El log `hu_parecida_medida` da el
  puntaje (sin texto) para calibrar. Con muchas HU conviene pasar la búsqueda a Azure AI Search.
- **Llamadas del Redactor-Revisor:** redactar cuesta 2 llamadas (planificar las consultas y responder). La revisión
  reutiliza la evidencia de la redacción (`evidencia_redactor` en el estado) y cuesta 1. Si esa evidencia no está
  (por ejemplo, el proceso se reinició entre los dos pasos), la revisión planifica y consulta como antes.

## Gobernanza

El documento de gobernanza de la IA está en **Ayuda › Gobernanza** (`src/data/ayudaGobernanza.js`): la ficha de
cada agente (Model Card), la política de uso aceptable, el escalado por baja confianza, el mapa de amenazas y
quién decide. Un agente nuevo necesita su ficha: la prueba de estructura lo exige.

## Convenciones

- Nombres en español y en singular (`listaAgente`, no `agentes`).
- Las clases de servicio terminan en `Service` (archivo y clase).
- Ningún `catch`/`except` vacío: al menos se registra un log.
- Confirmaciones con el modal de la aplicación (`useConfirmacion`), nunca con los cuadros nativos del navegador.
- El backend nunca registra el contenido que genera el modelo; solo el tipo de error.

## Orquestación: LangGraph y la alternativa en .NET

Se usó **LangGraph** (Python) por ser el más maduro: versión estable desde octubre de 2025 y en producción en grandes empresas. LangGraph existe en Python y TypeScript, no en C#. En un equipo .NET, el equivalente estable es **Microsoft Agent Framework** (versión 1.0 desde abril de 2026, para .NET y Python), que también ofrece flujos en grafo, estado guardado y pausas para las personas. La arquitectura se mantiene igual: agentes con su servidor MCP de solo lectura, contratos tipados, pausas humanas y aprobación siempre de una persona. Otra opción es la híbrida: la API y el negocio en .NET y el servicio de agentes en Python con LangGraph, comunicados por HTTP o Azure Service Bus.
