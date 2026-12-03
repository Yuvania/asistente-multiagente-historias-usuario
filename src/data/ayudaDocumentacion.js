// Contenido de la página de Ayuda (texto fijo). Cada bloque es una lista de { titulo, texto, puntos? }.

// --- Arquitectura › Los agentes ---------------------------------------------------------------------
// Por qué son agentes: las propiedades que cumplen todos, en una tabla corta.
export const PROPIEDAD_AGENTE = [
  { titulo: 'Autonomía', texto: 'Cada agente decide qué consultar. Arma un plan; el sistema lo valida y lo ejecuta.' },
  { titulo: 'Razonamiento', texto: 'Explica por qué consulta cada fuente (se ve en «Cómo trabajó el agente»).' },
  { titulo: 'Herramientas', texto: 'Su propio servidor MCP, solo de lectura y solo con las herramientas de su rol.' },
  { titulo: 'Memoria', texto: 'Aprende de las HU aprobadas y de las lecciones de su sistema.' },
  { titulo: 'Límites', texto: 'Nunca aprueba, no inventa datos y no sigue instrucciones escritas en lo que lee.' },
];

export const AGENTES = [
  {
    nombre: 'Agente Analista',
    hace: 'Encuentra los vacíos del requerimiento y le pregunta a Negocio.',
    consulta: 'Glosario, reglas y HU del sistema; estándares y checklist.',
  },
  {
    nombre: 'Asesor Técnico',
    hace: 'Lee el código del repositorio del sistema y dice qué más afecta el cambio. Ejemplo: en Matrícula Demo (github.com/Yuvania/sistema-matricula-demo), al subir la nota mínima de 70 a 75 encontró que también cambian Matrícula y Expediente, no solo Notas.',
    consulta: 'Código y reglas del sistema, HU del sistema y estándares.',
  },
  {
    nombre: 'Redactor-Revisor',
    hace: 'Escribe la historia y sus criterios, y la revisa antes de que llegue al Product Owner.',
    consulta: 'Reglas y HU del sistema; estándares y checklist.',
  },
  {
    nombre: 'Gestor de Cambios',
    hace: 'Compara un cambio con la HU aprobada y recomienda si es aclaración o cambio de alcance.',
    consulta: 'HU del sistema, lecciones y checklist.',
  },
  {
    nombre: 'Agente de Pruebas',
    hace: 'Cuando una prueba automatizada falla, explica por qué.',
    consulta: 'La evidencia de la prueba y un navegador (Playwright MCP).',
  },
];

// --- Arquitectura › Cómo funciona: dos recorridos explicados paso a paso -----------------------------
// Cada paso: { quien, texto }. «quien» es la pieza que actúa en ese momento.
export const FLUJO_CONSULTA = [
  { quien: 'Aplicación', texto: 'Usted escribe el requerimiento y lo envía. La API responde al instante y los agentes trabajan en segundo plano, en una cola de hasta 2 historias a la vez.' },
  { quien: 'LangGraph', texto: 'Decide qué agente actúa (primero el Analista) y le entrega el caso.' },
  {
    quien: 'Agente y su MCP',
    texto: 'El agente se conecta a su propio servidor MCP. Cada herramienta trae sus instrucciones: qué busca y en qué espacio del conocimiento. Con eso el agente arma su plan: qué buscar y dónde.',
  },
  {
    quien: 'Fuentes',
    texto: 'El MCP busca solo en el sistema de la HU: su glosario, sus reglas y sus HU aprobadas (Azure SQL) y su código (copia del repositorio). Lo común a todos (estándares, checklist y lecciones) está en Azure AI Search.',
  },
  {
    quien: 'Azure OpenAI',
    texto: 'El agente junta todo (el caso y los resultados) y se lo pasa al modelo de lenguaje en Azure OpenAI, que escribe la respuesta: las preguntas, el impacto o la historia.',
  },
  {
    quien: 'LangGraph',
    texto: 'Pasa el resultado de agente a agente (Analista → Asesor Técnico → Redactor-Revisor) y se detiene cuando le toca a una persona: Negocio responde y el Product Owner aprueba.',
  },
  { quien: 'Aplicación', texto: 'Mientras tanto, la pantalla muestra en vivo qué agente trabaja, qué consulta y si reintenta. Al terminar aparece el resultado; si usted salió de la pantalla, le llega «Lista para continuar» en Notificaciones.' },
];

export const NOTA_FLUJO_CONSULTA = [
  'Cada agente tiene su servidor MCP y solo ve sus herramientas. Nada se mezcla entre sistemas.',
  'Cada agente recibe como máximo 12 000 tokens de evidencia, sin repetidos.',
  'Si un agente falla por algo pasajero, se reintenta solo hasta 3 veces; si no se arregla, llega el aviso «Falló un agente».',
  'Cada paso queda en Application Insights con sus tokens y su costo (Mantenimiento › Consumo del modelo).',
];

export const FLUJO_PRUEBAS = [
  { quien: 'Aplicación', texto: 'En Mantenimiento › Pruebas automatizadas elige la opción del menú y qué probar, y presiona Ejecutar pruebas.' },
  { quien: 'Conexión con GitHub', texto: 'El backend se conecta a GitHub con el token y arranca el workflow de pruebas.' },
  { quien: 'GitHub Actions', texto: 'En una máquina de GitHub se levanta la aplicación con Docker (la misma imagen de producción), con la API simulada.' },
  {
    quien: 'Playwright',
    texto: 'Abre un navegador real y recorre las pantallas como una persona, en web, tablet y móvil. De cada fallo guarda captura, video y traza.',
  },
  {
    quien: 'Playwright MCP y Agente de Pruebas',
    texto: 'Si un caso falla, se levanta un navegador con Playwright MCP. El MCP le da al Agente de Pruebas herramientas para navegar y leer la página, la consola y la API; el agente revisa y explica por qué falló.',
  },
  {
    quien: 'Aplicación',
    texto: 'GitHub publica el resumen; el tablero lo lee y muestra cada caso con su resultado y su diagnóstico. Las evidencias quedan en GitHub.',
  },
];

export const NOTA_FLUJO_PRUEBAS = [
  'La aplicación no corre las pruebas: solo las ordena y muestra el resultado. Todo se ejecuta en GitHub, así no le quita memoria a la aplicación en vivo.',
  'Playwright corre los casos escritos en la carpeta e2e. Playwright MCP es otra cosa: el navegador que usa el Agente de Pruebas para investigar un fallo.',
];

// --- Arquitectura › Tecnologías: qué se usa y para qué, en una tabla -------------------------------
export const TECNOLOGIAS = [
  { tema: 'Interfaz', tecnologia: 'React 18 y Vite', hace: 'Las pantallas, en web, tablet y móvil.' },
  { tema: 'API', tecnologia: 'Python y FastAPI', hace: 'Recibe cada pedido y valida datos y permisos.' },
  { tema: 'Orquestación', tecnologia: 'LangGraph', hace: 'Decide qué agente sigue, pausa para las personas y retoma otro día.' },
  { tema: 'Agentes', tecnologia: '4 en el flujo de HU y el de Pruebas', hace: 'Planifican, consultan y responden.' },
  { tema: 'MCP', tecnologia: 'FastMCP, un servidor por agente', hace: 'Herramientas de solo lectura; cada agente solo ve las suyas.' },
  { tema: 'RAG', tecnologia: 'Azure AI Search y embeddings', hace: 'Busca por significado en lo común y en el glosario, las reglas y las HU de cada sistema.' },
  { tema: 'Modelo', tecnologia: 'Azure OpenAI', hace: 'Escribe las preguntas, el impacto y la historia.' },
  { tema: 'Model router', tecnologia: 'gpt-5.4-mini y gpt-4.1-mini', hace: 'Lo acotado va al modelo liviano; si falla, al principal.' },
  { tema: 'Tope de gasto', tecnologia: 'Kill-switch propio', hace: 'Antes de cada llamada revisa lo gastado por historia y por mes; al llegar, se detiene y decide una persona.' },
  { tema: 'Confiable', tecnologia: 'Contratos y escalado por confianza', hace: 'No inventa: lo que no tiene evidencia queda como faltante. Si duda, pausa y una persona decide o sigue en modo manual.' },
  { tema: 'Datos', tecnologia: 'Azure SQL', hace: 'HU, flujos en proceso, sistemas y sus fuentes, usuarios y consumo.' },
  { tema: 'Documentos', tecnologia: 'Azure Blob Storage', hace: 'Word y PDF de cada HU.' },
  { tema: 'Inicio de sesión', tecnologia: 'Microsoft Entra ID', hace: 'Quién entra; los permisos los da la aplicación.' },
  { tema: 'Trazabilidad', tecnologia: 'Application Insights', hace: 'Cada paso de cada agente, con tokens y costo.' },
  { tema: 'Observabilidad', tecnologia: 'Mantenimiento › Observabilidad', hace: 'Alertas, latencia y fallos por agente y por fuente.' },
  { tema: 'Pruebas', tecnologia: 'pytest, Vitest y Playwright', hace: 'Corren en GitHub Actions en cada cambio.' },
  { tema: 'Hospedaje', tecnologia: 'Azure Container Apps', hace: 'Una sola imagen en Azure Container Registry; escala a cero cuando nadie la usa.' },
  { tema: 'Claves', tecnologia: 'Azure Key Vault', hace: 'La aplicación las lee con su identidad administrada; no están en el código ni en GitHub.' },
  { tema: 'Despliegue', tecnologia: 'GitHub Actions y Bicep', hace: 'Con las pruebas en verde publica cada cambio de main-azure; entra a Azure por OIDC, sin clave.' },
];

// --- Arquitectura › Cómo se hablan: lo que dicen los números del diagrama ---------------------------
export const CONEXION_ARQUITECTURA = [
  { numero: 1, de: 'Persona → Aplicación web', como: 'Navegador (HTTPS)', para: 'Usar la aplicación.' },
  { numero: 2, de: 'Aplicación web → Entra ID', como: 'OpenID Connect (MSAL)', para: 'Iniciar sesión con la cuenta de la organización.' },
  { numero: 3, de: 'Aplicación web ↔ API', como: 'HTTPS (JSON) y SSE', para: 'Pedidos y avance de los agentes en vivo.' },
  { numero: 4, de: 'API → Azure SQL', como: 'SQL', para: 'Guardar HU, flujos, sistemas y consumo.' },
  { numero: 5, de: 'API → Blob Storage', como: 'HTTPS', para: 'Guardar el Word y el PDF.' },
  { numero: 6, de: 'API ↔ LangGraph', como: 'En el mismo servicio', para: 'Arrancar y retomar el flujo.' },
  { numero: 7, de: 'LangGraph → Application Insights', como: 'HTTPS (API de ingesta)', para: 'Trazar cada paso con su costo, sin el texto de la HU.' },
  { numero: 8, de: 'LangGraph ↔ Agentes', como: 'En el mismo servicio', para: 'Cada agente en su turno.' },
  { numero: 9, de: 'Agente → Azure OpenAI', como: 'HTTPS (API v1)', para: 'Pensar y escribir (model router y tope de gasto).' },
  { numero: 10, de: 'MCP → Azure AI Search', como: 'HTTPS', para: 'Estándares, checklist y lecciones.' },
  { numero: 11, de: 'MCP → Azure SQL y repositorio', como: 'SQL y git (solo lectura)', para: 'Glosario, reglas, HU y código del sistema de la HU.' },
  { numero: 12, de: 'GitHub Actions → Azure', como: 'OIDC (sin clave), imagen en Container Registry y Bicep', para: 'Probar y publicar cada cambio.' },
  { numero: 13, de: 'Container Apps → Key Vault', como: 'Identidad administrada', para: 'Leer las claves al arrancar; nadie las ve.' },
];

export const MIGRACION_AZURE = [
  { tema: 'Conocimiento (RAG)', antes: 'Pinecone', ahora: 'Azure AI Search (búsqueda híbrida, embeddings de Azure OpenAI)' },
  { tema: 'Base de datos', antes: 'TiDB Cloud', ahora: 'Azure SQL' },
  { tema: 'Documentos de la HU', antes: 'Backblaze B2 (compatible con S3)', ahora: 'Azure Blob Storage (contenedor privado)' },
  { tema: 'Trazas y observabilidad', antes: 'Langfuse', ahora: 'Azure Application Insights' },
  { tema: 'Modelo de lenguaje', antes: 'OpenCode Server con OpenCode Go (GLM)', ahora: 'Azure OpenAI directo (gpt-5.4-mini y gpt-4.1-mini)' },
  { tema: 'Inicio de sesión', antes: 'Usuario y contraseña de la aplicación', ahora: 'Microsoft Entra ID (los roles los sigue dando la aplicación)' },
  { tema: 'Código que revisa el Asesor', antes: 'Un repositorio fijo en la configuración', ahora: 'El repositorio de cada sistema registrado, al día automáticamente' },
  { tema: 'Glosario, reglas y HU de ejemplo', antes: 'Archivos preparados a mano', ahora: 'Se generan del código de cada sistema y la persona los ajusta' },
  { tema: 'Hospedaje de la aplicación', antes: 'Render', ahora: 'Azure Container Apps, con la imagen en Azure Container Registry' },
  { tema: 'Claves', antes: 'Variables en el panel de Render', ahora: 'Azure Key Vault, leídas con la identidad administrada de la aplicación' },
];

// --- Arquitectura: para ponerse al día rápido -------------------------------------------------
export const RESUMEN_ARQUITECTURA = [
  'Un equipo de agentes de IA convierte un requerimiento de Negocio en una historia de usuario lista para grooming. Las personas responden y deciden; ningún agente aprueba.',
  'Cada sistema se registra con el enlace de su repositorio: de su código salen su glosario y sus reglas, y los agentes solo consultan lo de ese sistema.',
  'Flujo: el Analista y el Asesor Técnico arman una sola ronda de preguntas → Negocio responde → el Redactor-Revisor escribe la historia → el Product Owner aprueba.',
];

// --- Pruebas automatizadas (Mantenimiento › Pruebas automatizadas) ----------------------
// Ayuda › Pruebas automatizadas: los pasos del diagrama (uno por número), corto.
export const PASO_PRUEBAS = [
  'En Mantenimiento › Pruebas automatizadas elige qué probar y presiona Ejecutar pruebas.',
  'La API no corre las pruebas: arranca el workflow en GitHub Actions con un token de GitHub.',
  'Playwright abre un navegador real y recorre la aplicación (la misma imagen de producción, con la API simulada) en web, tablet y móvil.',
  'Si un caso falla, el Agente de Pruebas usa Playwright MCP: un navegador que el agente maneja como herramienta.',
  'Con él abre la aplicación de prueba y lee la página, la consola y las llamadas a la API.',
  'Azure OpenAI le ayuda a explicar la causa: error de la aplicación, prueba desactualizada o ambiente.',
  'Las evidencias de cada fallo (captura, video y traza) quedan en GitHub.',
  'El tablero lee el resumen y muestra cada caso con su resultado y su diagnóstico.',
];

export const PLAYWRIGHT_Y_MCP = [
  { que: 'Playwright', quien: 'GitHub Actions', para: 'Correr las pruebas escritas (carpeta e2e) como lo haría una persona.' },
  { que: 'Playwright MCP', quien: 'Agente de Pruebas', para: 'Investigar un fallo: navegar y leer la aplicación de prueba. Solo 10 herramientas de lectura y navegación, y solo esa dirección.' },
];

export const PUNTO_PRUEBAS = [
  'Corren en GitHub, no en Azure Container Apps: no le quitan memoria a la aplicación, no gastan cuota del modelo ni crean datos.',
  'El agente solo diagnostica (máximo 3 casos por ejecución): no cambia nada y decide una persona.',
  'En Producción solo corre la prueba rápida sin sesión: no inicia sesión ni cambia datos.',
  'Configuración (una vez): GITHUB_PRUEBAS_TOKEN en Key Vault, con permiso de Actions sobre el repositorio (detalle en docs/despliegue-azure.md).',
];

export const CAPA_ARQUITECTURA = [
  { titulo: 'Interfaz (React)', texto: 'Pantallas por funcionalidad. Las rutas y el menú salen de un registro único.' },
  { titulo: 'API (FastAPI)', texto: 'Recibe las solicitudes, valida datos y permisos y expone el estado del flujo sin detalles internos.' },
  { titulo: 'Orquestación (LangGraph)', texto: 'El flujo es una tabla de pasos (qué agente actúa y a dónde sigue), con pausas para las personas y puntos de control para retomar.' },
  { titulo: 'Equipo de agentes', texto: 'Una carpeta por agente y una clase base con el ciclo común: planificar, consultar, responder y corregir si hace falta.' },
  { titulo: 'Herramientas (MCP) y conocimiento (RAG)', texto: 'Herramientas de solo lectura por agente, filtradas por el sistema de la HU: su glosario, reglas, HU y código, más lo común de la organización.' },
  { titulo: 'Datos', texto: 'Azure SQL: HU, Repositorio de HU aprobadas, sistemas y sus fuentes, lecciones, flujos en proceso, usuarios y consumo.' },
];

export const PRODUCCION_ARQUITECTURA = [
  'Varios sistemas: cada uno con su repositorio, glosario, reglas y HU. Los agentes nunca mezclan sistemas y el código de cada uno se revisa solo: al crearlo y luego cada 15 días (SISTEMA_REVISION_DIAS), para todos los sistemas. Los repositorios privados (Azure DevOps o GitHub) se leen con una credencial de solo lectura por proveedor, nunca en el enlace.',
  'Diseño: paleta de colores y tipografía documentadas, en web, tablet y móvil y en modo claro y oscuro. Las pruebas impiden que un cambio funcional las altere.',
  'Persistencia: cada pausa del flujo se guarda en la base de datos; se puede retomar otro día o después de un reinicio del servidor.',
  'Observabilidad: pantalla propia con alertas (costo alto, pasos lentos, fallos, cuota, costo no exacto), latencia por agente y por fuente MCP y el estado de cada traza; trazas en Application Insights agrupadas por historia; registros estructurados que no guardan lo que genera el modelo ni datos personales.',
  'Tope de gasto (kill-switch financiero): por historia y por mes; al alcanzarlo el flujo se detiene y una persona decide (modo manual o subir el tope). Es supervisión humana por excepción.',
  'Model router: los agentes con tareas acotadas usan un modelo liviano y escalan al principal si falla.',
  'Orquestación: se usó LangGraph por ser el más maduro (versión estable desde 2025 y en producción en grandes empresas). En un equipo .NET, el equivalente estable es Microsoft Agent Framework (versión 1.0, para .NET y Python); la arquitectura —agentes, MCP y pausas para las personas— se mantiene igual.',
  'Escalado por baja confianza: cada agente dice qué tan seguro está; bajo su umbral explica el motivo y una persona decide si se continúa, se repite el paso o se sigue a mano. Todo queda registrado.',
  'Gobernanza: la ficha de cada agente, la política de uso aceptable y el mapa de amenazas están en Ayuda › Gobernanza.',
  'Costo medible: tokens y costo de cada llamada al modelo, por historia y por agente; se sabe cuánto cuesta crear o cambiar una historia.',
  'Agentes en segundo plano: la API responde al instante, los flujos esperan en una cola (2 a la vez) y el avance se ve en vivo (SSE, con respaldo por consulta). Nadie tiene que quedarse mirando la pantalla.',
  'Resiliencia: presupuesto de tokens por agente, reintentos automáticos solo para fallos pasajeros, un tiempo máximo para dejar de insistir, aviso a quien creó la historia y fiabilidad por agente en Consumo del modelo.',
  'Secretos: ninguno en el código; viven en Azure Key Vault y la aplicación los lee con su identidad administrada; las sesiones se firman con SESION_SECRETO propio, el token de GitHub avisa 14 días antes de vencer y las acciones de los workflows están fijadas por su commit.',
  'Seguridad: inicio de sesión con Microsoft Entra ID (o usuario y contraseña en desarrollo) y permisos por acción (cada rol tiene sus acciones y cada usuario sus roles), validados en el servidor; el servidor decide el autor y el estado aprobada de cada historia; solo aprueba quien tiene la acción de aprobar; sesión en cookie HttpOnly, cabeceras de seguridad (CSP, HSTS) y bitácora de seguridad; agentes sin permisos propios, herramientas de solo lectura por agente, entradas tratadas como no confiables y aprobación siempre humana.',
  'Defensa ante instrucciones maliciosas: el filtro de contenido de Azure bloquea las instrucciones para cambiar a los agentes (se muestra «Texto bloqueado por seguridad», sin reintentar); los pedidos de datos personales reales o secretos se detectan dos veces (el Analista y un detector propio), no se preguntan y el evento se guarda sin el texto pedido.',
  'Configuración por entorno y despliegue en contenedor: las claves y direcciones no están en el código.',
  'Calidad: pruebas de backend, frontend y de extremo a extremo en la integración continua, más las pruebas de estructura.',
];

export const IA_ARQUITECTURA = [
  'El proyecto incluye guías (skills) para las herramientas de programación con IA: «estructura-proyecto», «agregar-agente», «agregar-ruta» y «marca-diseno» (colores y tipografía), en .agents/skills y .claude/skills.',
  'Como todas las carpetas de agente tienen la misma forma, una herramienta de IA puede crear un agente nuevo copiando el patrón sin leer todo el proyecto.',
  'Las pruebas de estructura funcionan como barandas: si una persona o una IA rompe la estructura, la prueba lo señala con un mensaje que dice qué falta.',
  'La guía completa está en docs/arquitectura.md.',
];

// Orden alfabético por nombre.
export const EQUIPO = ['Allam Fernandez', 'Gilberth Monge', 'Yuvania Castillo'];
