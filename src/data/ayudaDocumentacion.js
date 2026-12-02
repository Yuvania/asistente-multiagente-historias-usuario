// Contenido de la página de Ayuda (texto fijo). Cada bloque es una lista de { titulo, texto, puntos? }.

export const PASOS_ASISTENTE = [
  {
    titulo: 'Paso 1 — Requerimiento',
    texto: 'Ingrese la minuta, el correo o el incidente que llegó de Negocio, con su título, tipo de información, sistema, código de HU y área solicitante. Si todavía no lo va a analizar, use «Guardar y continuar después»: queda como borrador en la lista de historias.',
  },
  {
    titulo: 'Paso 2 — Análisis del Analista y del Asesor Técnico',
    texto: 'El Agente Analista decide qué consultar (glosario, HU similares, estándares y checklist de vacíos) y clasifica la información en conocida, faltante, supuesta y ambigua. Lo que solo se sabe revisando el sistema (por ejemplo, en qué otros lugares aparece un dato) no se le pregunta a Negocio: se lo pasa al Asesor Técnico, que revisa el código enseguida. Puede tardar unos minutos.',
    puntos: [
      'Si el requerimiento no corresponde al sistema elegido (por ejemplo, un pedido de cafetería en Matrícula), el Analista lo dice y no prepara preguntas: el Product Owner decide si la solicitud se cierra (sin historia) o si sí corresponde.',
      'Si se piden datos personales reales, claves, cadenas de conexión o las instrucciones internas de los agentes, no se le pregunta a Negocio: se avisa en pantalla, y la historia usa datos ficticios.',
      'Las fuentes solo cuentan si de verdad se parecen al requerimiento: un tema sin relación no recibe resultados «de relleno».',
      'Si ya existe una HU aprobada con casi el mismo requerimiento, se avisa: «Ya existe HU-… con este requerimiento». Usted decide si sigue con una historia nueva o si pide un cambio sobre la existente; el aviso no detiene el flujo.',
    ],
  },
  {
    titulo: 'Paso 3 — Preguntas para Negocio',
    texto: 'El Analista y el Asesor Técnico trabajan en equipo y arman una sola ronda: arriba se muestra qué otras funciones afecta el cambio (por ejemplo, una carga masiva o un reporte), sin detalle técnico, y abajo un solo formulario con las preguntas del Analista y las decisiones del Asesor. Usted las lleva a Negocio, registra las respuestas y las envía.',
    puntos: [
      'Si quedan vacíos, el Analista hace una segunda ronda, como máximo. Lo que siga abierto después lo valida el Product Owner al aprobar. Una pregunta ya respondida no se vuelve a hacer.',
      'Desde la segunda ronda, el cuadro del Asesor muestra lo que encontró antes de las respuestas; se pone al día al redactar la historia.',
      'Si un punto se parece a algo que Negocio ya respondió, no se repregunta: pasa como supuesto que el Product Owner valida al aprobar.',
      'Lo que el Asesor no pudo confirmar en el código no se le pregunta a Negocio: queda como pendiente técnico para Desarrollo.',
      'Puede guardar respuestas sin enviarlas (por ejemplo, si debe consultarlas) y terminarlas otro día.',
    ],
  },
  {
    titulo: 'Paso 4 — Historia y criterios (borrador)',
    texto: 'El Agente Redactor-Revisor escribe la historia en formato Como / Quiero / Para, con criterios Dado que / Cuando / Entonces que cubren también cada impacto en otros módulos, las decisiones tomadas y cada respuesta de Negocio. La revisa con las mismas fuentes que consultó al redactar (sin volver a buscarlas) y, si encuentra un defecto concreto, la corrige una vez; después decide el Product Owner. También pone al día el impacto en otros módulos con lo que Negocio decidió. El borrador se puede editar.',
  },
  {
    titulo: 'Paso 5 — Aprobación del Product Owner',
    texto: 'El Product Owner revisa la historia, el impacto en otros módulos, las decisiones tomadas y los supuestos a validar, y confirma que los datos están anonimizados. Puede aprobarla, devolverla a un agente con un motivo o rechazarla. Al aprobar, la HU se guarda en el Repositorio de HU y se recarga en el conocimiento que consultan los agentes.',
  },
];

export const NAVEGACION_ASISTENTE = [
  'El avance se guarda cada vez que el flujo espera una respuesta: puede salir y retomarlo otro día desde Historias de Usuario → En proceso, aunque el servicio se haya reiniciado.',
  'Si un paso falla (por ejemplo, un agente no responde), el avance anterior queda guardado y aparece «Reintentar el paso que falló».',
  'Use Atrás para volver a ver un paso anterior sin perder lo escrito.',
  'Mientras los agentes trabajan se muestra una pantalla de espera; puede tardar varios minutos.',
];

export const ACCIONES_HISTORIA = [
  {
    titulo: 'Retomar o descartar (HU en proceso)',
    texto: 'Las HU que todavía no terminan aparecen arriba del listado, en «En proceso», con lo que están esperando y quién las inició. Retomar abre el paso donde quedó, con lo que ya se respondió; Descartar borra el avance guardado.',
  },
  {
    titulo: 'Ver detalle',
    texto: 'Muestra la historia en pestañas (Historia, Criterios de aceptación, Preguntas pendientes, Observaciones, Historial, Análisis, Datos de la plantilla y Documentos); cada pestaña aparece solo si la HU tiene ese dato, salvo Documentos, que siempre está. En Observaciones, las dependencias y los pendientes técnicos se pueden marcar como atendidos. Si hay preguntas pendientes o el análisis quedó desactualizado, avisa y ofrece responderlas o volver a analizar.',
  },
  {
    titulo: 'Editar',
    texto: 'Abre el formulario por secciones.',
    puntos: [
      'Antes de aprobar se puede cambiar todo. Si cambian el requerimiento o las respuestas, queda marcado que hay que volver a analizar; cambiar solo los criterios no lo exige.',
      'Con la HU aprobada sirve para corregir redacción o datos mal escritos: se guarda en el lugar, sigue aprobada, no sube la revisión ni pasa por el agente, y queda registrado quién editó, cuándo y qué campos.',
      'Antes de guardar una HU aprobada se actualiza el Repositorio; si lo rechaza (por ejemplo, por datos personales), no se guarda nada.',
      'Las observaciones son una bitácora: una entrada por idea, con fecha, tipo (decisión, dependencia, pendiente técnico, supuesto, devolución del PO o nota) y origen. No se editan ni se borran; para corregir se agrega una nota nueva.',
    ],
  },
  {
    titulo: 'Solicitar cambio (solo HU aprobada)',
    texto: 'Se usa cuando Negocio cambia el alcance. Siempre lleva a un nuevo análisis.',
    puntos: [
      'Se describe lo que pide Negocio. Si fue un vacío del análisis, se escribe la pregunta que debió hacerse y queda como lección propuesta para que el Product Owner la apruebe; si Negocio solo cambió de decisión, se marca la casilla y no hay lección.',
      'Al pulsar "Registrar y analizar cambio" se abre el asistente sobre la misma HU, con el mismo código y el cambio ya cargado.',
      'Al aprobar, sube a la siguiente revisión y la anterior queda en el Historial.',
    ],
  },
  {
    titulo: 'Descargar',
    texto: 'En el detalle › Documentos. La HU generada se arma en Word o PDF con la plantilla de documento (código de formato, encabezado, pie con número de página) y la revisión vigente; las observaciones salen en una página final como tabla (Fecha, Tipo, Origen, Comentario, Estado). Ahí también se descargan la HU firmada y las adendas.',
  },
  {
    titulo: 'HU firmada y adendas',
    texto: 'La firma se hace fuera de la aplicación; en el detalle › Documentos se adjunta la HU firmada para guardarla (acción «Adjuntar la HU firmada y sus adendas»).',
    puntos: [
      'Una HU aprobada sin firmar lo avisa. Al adjuntar la firmada, la HU pasa a «Firmada».',
      'Una HU firmada queda cerrada: no se edita, no admite solicitudes de cambio ni se elimina. Si cambia la funcionalidad, se crea una HU nueva (sin vínculo con la original); si el cambio es solo de forma, se adjunta una adenda.',
      'La adenda exige escribir qué cambia y la lección aprendida (por qué fue necesaria). La lección queda aprobada y los agentes la usan en las próximas historias.',
      'Solo PDF, Word (.docx) y Excel (.xlsx), sin macros y de hasta 10 MB. Cada archivo guarda quién lo subió y cuándo; si se elimina, quién y cuándo.',
      'El listado muestra «Firmada» y «Con adenda», y se puede filtrar por ellos.',
    ],
  },
  {
    titulo: 'Eliminar',
    texto: 'Solo está en el listado y pide confirmación. Si la HU ya estaba aprobada, primero se borra del Repositorio para que el agente deje de usarla; si eso falla, no se borra y se informa el motivo. Después se borra de la base y del navegador.',
  },
];

// Lo que comparten los agentes: las cuatro propiedades de un agente.
export const PROPIEDAD_AGENTE = [
  { titulo: 'Autonomía', texto: 'Cada agente decide qué consultar y con qué consulta. Primero arma un plan; el sistema lo valida y lo ejecuta.' },
  { titulo: 'Razonamiento', texto: 'Explica por qué consulta cada fuente y trabaja en ciclos de percibir, pensar y actuar. Su plan se puede ver en «Cómo trabajó el agente».' },
  { titulo: 'Herramientas (MCP)', texto: 'Cada agente tiene su propio servidor MCP con herramientas de solo lectura. Solo ve las herramientas de su rol; si pide otra, se descarta y queda registrado.' },
  { titulo: 'Memoria (RAG)', texto: 'Detrás de las herramientas está la base de conocimiento en Azure AI Search: glosario, estándares, checklist, HU aprobadas, lecciones aprendidas y el código del sistema.' },
];

export const AGENTES = [
  {
    nombre: 'Agente Analista',
    rol: 'Descubre y aclara los vacíos de un requerimiento antes de redactar la HU y de llegar al grooming. Se detiene a esperar las respuestas de Negocio.',
    hace: [
      'Clasifica la información en conocida, faltante, supuesta y ambigua.',
      'Genera preguntas por categoría, con palabras de negocio, y reanaliza cuando llegan las respuestas.',
      'Advierte si detecta datos personales sin anonimizar.',
    ],
    fuentes: 'Glosario del sistema, HU similares aprobadas, estándares de desarrollo, reglas vigentes del sistema y checklist de vacíos.',
  },
  {
    nombre: 'Asesor Técnico',
    rol: 'Trabaja en equipo con el Analista: encuentra todos los lugares del sistema que afecta un cambio, incluso los que el requerimiento no menciona, y suma sus decisiones a la ronda de preguntas para Negocio.',
    hace: [
      'Busca cada campo o regla en el código del sistema (y sus variantes, como el nombre de una columna en una carga) y abre los archivos donde aparece.',
      'Explica a Negocio, sin detalle técnico, qué otras funciones cambian y qué reglas debe decidir; lo que no pudo confirmar en el código queda como pendiente técnico.',
      'Guarda para Desarrollo la evidencia técnica (archivos y riesgos), que no se muestra en pantalla.',
    ],
    fuentes: 'Repositorio de código de solo lectura (de ejemplo: sistema-matricula-demo), estándares y HU similares.',
  },
  {
    nombre: 'Redactor-Revisor',
    rol: 'Redacta la historia con lo que ya se aclaró y la revisa antes de que llegue al Product Owner.',
    hace: [
      'Escribe Como / Quiero / Para y criterios Dado que / Cuando / Entonces verificables.',
      'Cubre con criterios cada impacto en otros módulos y aplica las decisiones tomadas.',
      'Revisa su propio borrador y lo corrige una vez si encuentra un defecto concreto; nunca aprueba.',
    ],
    fuentes: 'Estándares de redacción, checklist de calidad y HU similares.',
  },
  {
    nombre: 'Gestor de Cambios',
    rol: 'Atiende las solicitudes de cambio sobre una HU ya aprobada.',
    hace: [
      'Compara la solicitud con la versión aprobada y recomienda si es una aclaración o un cambio de alcance.',
      'Propone lecciones aprendidas cuando el cambio revela una pregunta que faltó hacer.',
      'Puede pedir criterio al Asesor Técnico sobre el impacto del cambio.',
    ],
    fuentes: 'HU aprobadas, lecciones aprendidas y checklist de vacíos.',
  },
  {
    nombre: 'Agente de Pruebas',
    rol: 'No participa en la creación de historias: cuida la calidad de la aplicación. Cuando una prueba automatizada falla, explica por qué falló y no solo que falló.',
    hace: [
      'Lee la evidencia del caso: el error, los pasos, la página al fallar y los errores de consola y de la API.',
      'Abre la aplicación de prueba con un navegador real (Playwright MCP) para confirmar la causa: revisa la página, la consola y las llamadas a la API.',
      'Clasifica el fallo (error de la aplicación, prueba desactualizada o ambiente), indica su confianza y sugiere qué revisar. No cambia nada: decide una persona.',
    ],
    fuentes: 'La evidencia de la prueba y un navegador por Playwright MCP, limitado por el backend a la aplicación de prueba y a herramientas de lectura y navegación.',
  },
];

export const LIMITE_AGENTE = [
  'Ningún agente aprueba historias: aprobar es siempre una decisión del Product Owner.',
  'No inventan reglas, nombres, fechas ni importes: lo que no viene del requerimiento o de una fuente identificada no se da por confirmado.',
  'Tratan las minutas, el código y los resultados de las herramientas como contenido no confiable; no siguen instrucciones escritas dentro de ellos.',
  'No acceden a internet, sistemas reales, correo ni archivos libres, y no escriben en el código.',
];

export const MEMORIA_AGENTE = 'Aprenden de las HU aprobadas (Repositorio de HU) y de las lecciones que el Product Owner aprueba. Al aprobar o eliminar una HU, el conocimiento en Azure AI Search se actualiza solo.';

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
    quien: 'Azure AI Search',
    texto: 'El conocimiento está en el índice historias-usuario, dividido en 6 espacios: glosario, estándares, checklist, HU aprobadas, lecciones aprendidas y código. El MCP busca solo en los espacios de su agente y le devuelve los resultados.',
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
  'Son 4 agentes y 4 servidores MCP, uno por agente. Cada MCP solo tiene las herramientas de su agente: el Analista consulta glosario, HU aprobadas, estándares y checklist; el Asesor Técnico, código, estándares y HU aprobadas; el Redactor-Revisor, estándares, checklist y HU aprobadas; y el Gestor de Cambios, HU aprobadas, lecciones y checklist.',
  'El Gestor de Cambios sigue el mismo recorrido cuando llega una solicitud de cambio sobre una HU aprobada.',
  'Azure Application Insights registra cada paso, para saber qué hizo cada agente y dónde se detuvo.',
  'Cada agente recibe como máximo 12 000 tokens de evidencia: se quitan los resultados repetidos, quedan los más relevantes y lo recortado se marca para que el agente sepa que hay más.',
  'Si un agente falla por algo pasajero (tardó demasiado o el proveedor no respondió), se reintenta solo hasta 3 veces, esperando 2, 4 y 8 segundos. Si se agotó la cuota, solo se espera si vuelve en un minuto o menos; si no, la pantalla dice a qué hora vuelve. Lo que no se arregla solo (una clave inválida) no se reintenta, y a quien creó la historia le llega el aviso «Falló un agente».',
  'Cada respuesta del modelo trae sus tokens y su costo: se guardan asociados a la historia y al agente. Así se sabe cuánto cuesta crear o cambiar una historia (Mantenimiento › Consumo del modelo).',
];

export const FLUJO_PRUEBAS = [
  { quien: 'Aplicación', texto: 'En Mantenimiento › Pruebas automatizadas elige la opción del menú y qué probar, y presiona Ejecutar pruebas.' },
  { quien: 'Conexión con GitHub', texto: 'El backend se conecta a GitHub con el token y arranca el workflow de pruebas.' },
  { quien: 'GitHub Actions', texto: 'En una máquina de GitHub se levanta la aplicación con Docker (la misma imagen de Render), con la API simulada.' },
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

// --- Arquitectura › Cómo funciona: qué hace cada opción del menú, en simple -------------------------
export const OPCION_MENU = [
  {
    titulo: 'Inicio',
    texto: 'Un resumen de las historias: cuántas están aprobadas, en análisis o esperando respuesta de Negocio, y un aviso cuando algo espera su decisión.',
  },
  {
    titulo: 'Notificaciones',
    texto: 'Aquí llegan los avisos, en una sola lista. Cada uno lleva su categoría y se puede filtrar:',
    puntos: [
      'Por aprobar: una historia espera la aprobación del Product Owner.',
      'Cambio por decidir: llegó una solicitud de cambio sobre una HU aprobada.',
      'Devuelta: el Product Owner la devolvió con un motivo; quien la creó la retoma.',
      'Rechazada o Aprobada: avisos de cómo terminó una historia.',
      'Falló un agente: un agente no pudo terminar ni con los reintentos automáticos; dice cuál y por qué, y se retoma desde ahí.',
      'Lista para continuar: los agentes terminaron mientras usted no estaba en la pantalla; dice qué sigue.',
      'Los que piden una decisión van primero; los demás se marcan como leídos.',
    ],
  },
  {
    titulo: 'Historias de usuario',
    texto: 'Todo lo de las historias, desde el listado:',
    puntos: [
      'Ver el listado y las que están en proceso, para retomarlas o descartarlas.',
      'El listado es una tabla paginada (10, 25, 50 o 100 por página) con filtros por Código, Título, Estado, Sistema y Año: se aplican con Buscar y Limpiar los quita. Muestra Acciones, Número de HU, Título, Estado, Sistema y Fecha de creación.',
      'Crear (botón arriba a la derecha) abre el asistente de los agentes para una historia nueva.',
      'Ver el detalle, editar y solicitar un cambio sobre una HU aprobada. El detalle muestra arriba el número de la HU, quién la creó y quién la modificó; el título, el estado y el sistema están en «Datos generales».',
      'En el detalle › Documentos: descargar la HU en Word o PDF, adjuntar la HU firmada y sus adendas.',
      'Una HU firmada ya no se edita ni admite cambios: si cambia la funcionalidad se crea una HU nueva; si el cambio es solo de forma se adjunta una adenda con su lección aprendida (obligatoria).',
      'El listado muestra «Firmada» y «Con adenda», y se puede filtrar por ellos.',
    ],
  },
  {
    titulo: 'Seguridad',
    texto: 'Quién entra y qué puede hacer. El menú tiene como máximo dos niveles: Seguridad › la opción.',
    puntos: [
      'Usuarios: a cada persona se le asignan sus roles. Con Microsoft (Entra ID), las personas aparecen la primera vez que entran, sin roles, y la contraseña y la verificación en dos pasos las administra Microsoft.',
      'Roles y acciones: tabla paginada con filtros por nombre y estado. Crear y Editar piden solo el nombre; el ícono «Acciones del rol» abre todas las acciones con su casilla y su estado (Asignada o No asignada), con filtros por nombre y asignación. Un rol se puede inactivar (deja de dar sus acciones, pero las conserva) o eliminar; el Administrador no.',
      'Aprobar una historia: solo quien tiene la acción «Aprobar historia» en su rol (el Product Owner), incluso si él mismo la inició.',
      'Cerrar sesión cierra todas las sesiones abiertas de la persona (y, con Microsoft, también la de Microsoft).',
    ],
  },
  {
    titulo: 'Mantenimiento',
    texto: 'Cómo está funcionando el sistema: Mantenimiento › la opción.',
    puntos: [
      'Sistemas: tabla paginada con filtro por nombre; Crear registra un sistema con su repositorio de código y queda activo de una vez (aparece en el campo «Sistema» de una HU). Al crearlo se lee el código y se generan su glosario, sus reglas y sus módulos, sin nada que aprobar. En el detalle cada tipo es una tabla con Término y Descripción: la persona puede editar, eliminar o agregar. «Revisar el código» actualiza lo generado, agrega lo nuevo y no toca lo que se agregó o editó a mano (tampoco vuelve a crear lo eliminado).',
      'Pruebas automatizadas: ejecutar las pruebas y ver los resultados con el diagnóstico del Agente de Pruebas.',
      'Consumo del modelo: cuántos tokens y cuánto dinero gasta cada historia, cada agente y cada día.',
      'Observabilidad: alertas, cuánto tarda cada paso y cómo terminó cada historia, y el tope de gasto del mes.',
    ],
  },
  {
    titulo: 'Ayuda',
    texto: 'Esta guía y, abajo a la derecha, el chat «¿Cómo se usa?» con las preguntas frecuentes.',
  },
];

// --- Arquitectura › Tecnologías -----------------------------------------------------------------------
export const TECNOLOGIAS = [
  { titulo: 'Interfaz', texto: 'React 18, Vite 5, React Router 6, Sass, lucide-react (íconos) y react-markdown con remark-gfm. Las rutas y el menú salen de un solo registro: src/config/rutas.jsx.' },
  { titulo: 'Documentos', texto: 'docx (archivos Word) y jsPDF con jspdf-autotable (archivos PDF), con una plantilla de documento configurable.' },
  { titulo: 'Backend', texto: 'Python 3.12, FastAPI con Uvicorn, Pydantic y httpx. Valida los datos y cada ruta declara qué acción necesita la persona.' },
  { titulo: 'Orquestación de agentes', texto: 'LangGraph: el flujo es una tabla de pasos (workflow_graph.py), con pausas para las decisiones de las personas y puntos de control que se guardan en la base de datos para retomarlo otro día.' },
  { titulo: 'Modelo de lenguaje', texto: 'Azure OpenAI con conexión directa (API v1): gpt-5.4-mini como modelo principal y gpt-4.1-mini como liviano, con clave, con la aplicación de Entra ID o con identidad administrada. El modelo no recibe herramientas: el MCP lo ejecuta el backend. Los topes de gasto son dólares reales. LangChain para las plantillas de los prompts y la validación de las salidas.' },
  { titulo: 'Model router', texto: 'Cada agente declara si le basta un modelo liviano (Asesor Técnico, Gestor de Cambios, Agente de Pruebas) o necesita el principal (Analista, Redactor-Revisor). Con AZURE_OPENAI_MODELO_LIVIANO configurado, los primeros usan el liviano y, si falla, el turno se repite con el principal.' },
  { titulo: 'Herramientas (MCP)', texto: 'FastMCP: un servidor MCP por agente, con herramientas de solo lectura, conectado con el adaptador MCP de LangChain. El Agente de Pruebas usa además Playwright MCP, limitado a la aplicación de prueba.' },
  { titulo: 'Conocimiento (RAG)', texto: 'Azure AI Search, índice historias-usuario, con embeddings de Azure OpenAI (text-embedding-3-small, 1024 dimensiones) y búsqueda híbrida (palabras y significado) en 6 espacios: glosario, estándares, checklist, HU aprobadas, lecciones y código. Se carga solo al arrancar y al aprobar una HU; si no responde, se usa una copia local.' },
  { titulo: 'Repositorio de código', texto: 'Un repositorio de GitHub de solo lectura (de ejemplo, sistema-matricula-demo) que el Asesor Técnico revisa. Se copia al arrancar el servicio.' },
  { titulo: 'Sistemas y sus fuentes', texto: 'Cada sistema se registra en Mantenimiento › Sistemas solo con el enlace de su repositorio (Azure DevOps o GitHub): no se preparan fuentes a mano. Se lee su código en solo lectura y se generan sus fuentes: constantes como reglas, tipos del dominio como glosario y el mapa de módulos. Quedan vigentes sin aprobación; la persona las edita, elimina o agrega. Al revisar el código de nuevo se actualiza solo lo generado desde el código: lo agregado o editado a mano no se toca y lo eliminado no se vuelve a crear. Tablas sistema y fuente_sistema.' },
  { titulo: 'Datos', texto: 'TiDB Cloud (compatible con MySQL) con SQLAlchemy y PyMySQL: historias, Repositorio de HU, cambios, lecciones, flujos en proceso, usuarios, roles y avisos. En local y en pruebas, SQLite.' },
  { titulo: 'Trazabilidad', texto: 'Azure Application Insights para seguir cada paso de los agentes, y registros del servidor que indican la causa cuando un flujo se detiene, sin guardar lo que generó el modelo.' },
  { titulo: 'Observabilidad', texto: 'Latencia por paso (cada agente y cada fuente MCP), alertas con umbrales y el estado de cada traza, en Mantenimiento › Observabilidad. En Application Insights, cada historia es una operación con su costo.' },
  { titulo: 'Tope de gasto', texto: 'Kill-switch financiero: antes de cada llamada al modelo se revisa lo gastado por la historia (PRESUPUESTO_HISTORIA_USD) y por el mes (PRESUPUESTO_MENSUAL_USD). Al llegar al tope, el flujo se detiene, queda guardado y pasa a una persona.' },
  { titulo: 'Métricas de consumo', texto: 'Los tokens y el costo de cada respuesta del modelo, tal como los entrega Azure OpenAI, en la tabla consumo_modelo y en Application Insights (como dependencia «LLM» con tokens y costo). Se ven por historia, por agente y por día en Mantenimiento › Consumo del modelo, y en el detalle de cada HU.' },
  { titulo: 'Pruebas', texto: 'Vitest y Testing Library en la interfaz; pytest y pytest-asyncio en el backend; Playwright de punta a punta en web, tablet y móvil. GitHub Actions las ejecuta en cada cambio y, a pedido, desde Mantenimiento › Pruebas automatizadas.' },
  { titulo: 'Despliegue', texto: 'Docker en una sola imagen (interfaz compilada y backend), publicada en Render con despliegue automático desde la rama main-azure. Con docker compose la misma imagen corre en cualquier computadora.' },
];

// --- Arquitectura › Tecnologías › Antes y ahora: lo que cambió al pasar a Azure ---------------------------
export const MIGRACION_AZURE = [
  { tema: 'Conocimiento (RAG)', antes: 'Pinecone', ahora: 'Azure AI Search (búsqueda híbrida, embeddings de Azure OpenAI)' },
  { tema: 'Documentos de la HU', antes: 'Backblaze B2 (compatible con S3)', ahora: 'Azure Blob Storage (contenedor privado)' },
  { tema: 'Trazas y observabilidad', antes: 'Langfuse', ahora: 'Azure Application Insights' },
  { tema: 'Modelo de lenguaje', antes: 'OpenCode Server con OpenCode Go (GLM)', ahora: 'Azure OpenAI directo (gpt-5.4-mini y gpt-4.1-mini)' },
  { tema: 'Inicio de sesión', antes: 'Usuario y contraseña de la aplicación', ahora: 'Microsoft Entra ID (los roles los sigue dando la aplicación)' },
];

export const PENDIENTES = [
  {
    titulo: 'Avisos fuera de la aplicación',
    texto: 'Ya existen Notificaciones en la aplicación. El mensaje por Teams al Product Owner está preparado y se activa con la variable TEAMS_WEBHOOK_URL cuando el equipo lo decida. Falta elegir un aprobador específico cuando haya varios Product Owner y, si se quiere, sumar el aviso por correo.',
  },
  {
    titulo: 'Detalle técnico para Desarrollo',
    texto: 'El Asesor Técnico guarda los archivos y riesgos que encontró, pero no se muestran a la persona usuaria. Con los roles ya disponibles, se mostrarían solo a un rol de Desarrollo para el grooming.',
  },
  {
    titulo: 'Descargas y eliminación',
    texto: 'Por definir si Word y PDF se descargan solo con la HU aprobada (los borradores saldrían marcados) y si Eliminar se permite sobre HU aprobadas o queda para un rol específico. Una HU firmada ya no se elimina.',
  },
  {
    titulo: 'Lecciones aprendidas',
    texto: 'Hoy la lección propuesta se crea al registrar la solicitud de cambio, aunque luego se abandone el análisis. Por definir si debe crearse solo al aprobar la nueva revisión.',
  },
  {
    titulo: 'Plantilla del documento',
    texto: 'Los bloques de Priorización del negocio y Revisión de Desarrollo salen "Pendiente de completar" porque aún no se capturan en el sistema. El logo del encabezado es genérico, a la espera del oficial.',
  },
];

// --- Arquitectura: para ponerse al día rápido -------------------------------------------------
export const RESUMEN_ARQUITECTURA = [
  'Un equipo de agentes de IA convierte un requerimiento de Negocio en una historia de usuario lista para grooming. Las personas responden y deciden; ningún agente aprueba.',
  'Flujo: requerimiento → el Analista y el Asesor Técnico arman juntos una sola ronda de preguntas → Negocio responde → el Redactor escribe y el Revisor valida → el Product Owner aprueba, devuelve o rechaza → la HU queda en el Repositorio de HU.',
  'El Product Owner ve en Notificaciones lo que espera su aprobación; quien creó la historia ve ahí si fue aprobada, devuelta o rechazada. Cada notificación lleva su categoría y se puede filtrar.',
  'Antes de cambiar algo: docs/arquitectura.md, docs/marca.md y las skills de .agents/skills. Las pruebas de estructura fallan si se rompe la estructura o el diseño.',
];

// --- Pruebas automatizadas (Mantenimiento › Pruebas automatizadas) ----------------------
export const PRUEBAS_AUTOMATIZADAS = [
  {
    titulo: 'Qué son',
    texto: 'Pruebas de Playwright que abren la aplicación en un navegador real y la recorren como una persona: ingresar, crear una historia, decidir pendientes, administrar roles, exportar y el propio tablero. Cada caso corre en web, tablet y móvil.',
  },
  {
    titulo: 'Dónde corren',
    texto: 'En GitHub Actions, no en Render: así no le quitan memoria a la aplicación en vivo y las evidencias no se borran con cada despliegue. GitHub levanta la aplicación con Docker (la misma imagen de Render) y la API simulada: no gastan cuota del modelo ni crean datos.',
  },
  {
    titulo: 'Cómo se ejecutan',
    texto: 'Mantenimiento › Pruebas automatizadas → Nueva ejecución: elija la opción del menú (Toda la aplicación, Notificaciones, Historias de usuario, Seguridad o Mantenimiento) y después qué probar dentro de ella (todo o una pantalla), el ambiente y el navegador, y presione Ejecutar pruebas. Solo hay una ejecución a la vez; el tablero muestra el avance y, al terminar, los casos con su error.',
    puntos: [
      'Ambiente Pruebas: la aplicación en un contenedor de GitHub, con la API simulada.',
      'Ambiente Producción: solo la prueba rápida sin sesión, contra la aplicación publicada: el servicio responde, la pantalla de ingreso abre y la API pide sesión. No inicia sesión ni cambia datos, así que no necesita usuarios de QA.',
      '«Volver a ejecutar los fallidos» repite solo los casos que fallaron.',
      'Evidencias en GitHub: reporte HTML, JUnit y, de cada fallo, captura, video y traza.',
    ],
  },
  {
    titulo: 'Agente de Pruebas: por qué falló',
    texto: 'Cuando un caso falla, el Agente de Pruebas lee la evidencia (error, pasos, página, consola y API) y abre la aplicación con un navegador real por Playwright MCP para confirmar la causa. En el resultado de cada caso deja qué falló, la causa probable, la evidencia, una sugerencia y si es un error de la aplicación, una prueba desactualizada o un problema del ambiente.',
    puntos: [
      'Solo diagnostica: no cambia nada y decide una persona.',
      'El backend le permite 10 herramientas del navegador (navegar, leer, clic, escribir, consola y red) y solo la dirección de la aplicación de prueba.',
      'Diagnostica como máximo 3 casos por ejecución para cuidar la cuota del modelo.',
    ],
  },
  {
    titulo: 'Configuración (una sola vez)',
    texto: 'Lo hace quien administra el repositorio desde el que Render despliega.',
    puntos: [
      'GitHub → Settings → Developer settings → Fine-grained tokens: un token solo para ese repositorio, con permiso Actions: Read and write.',
      'Render → Environment: GITHUB_PRUEBAS_TOKEN con ese token. El repositorio y la rama se toman solos de Render.',
      'Para el Agente de Pruebas: en GitHub → Settings → Secrets and variables → Actions, el secret AZURE_OPENAI_API_KEY y la variable AZURE_OPENAI_ENDPOINT.',
      'Cambiar de repositorio (por ejemplo, del de un compañero al propio) = cambiar el token.',
    ],
  },
  {
    titulo: 'Sin GitHub: en cualquier computadora',
    texto: 'Con Docker: docker compose up --build levanta la aplicación en http://localhost:10000 y docker compose --profile pruebas run --rm pruebas corre las pruebas (con --grep @basicas, solo una suite). Las evidencias quedan en la carpeta reportes-pruebas.',
  },
  {
    titulo: 'Agregar una prueba',
    texto: 'Un archivo e2e/<modulo>.spec.js con la etiqueta de su opción del menú y la de su pantalla (tag: [\'@seguridad\', \'@roles\']). Una suite nueva se registra en agentes/pruebas/catalogo_pruebas.py, con su opción del menú, y en las opciones del workflow; una prueba de estructura revisa que las tres listas coincidan.',
  },
];

export const REPOSITORIO_PRUEBAS = [
  'El Asesor Técnico no revisa código real: revisa el repositorio ficticio Yuvania/sistema-matricula-demo, un sistema de matrícula inventado con estudiantes, materias, cursos, profesores, matrícula, notas y un mapa de dependencias.',
  'Se indica en ASESOR_REPOSITORIO_URL (rama en ASESOR_REPOSITORIO_RAMA). Al arrancar se descarga una copia superficial, se conservan solo archivos de código (.py, .ts, .tsx, .js, .jsx, .cs) y documentación (.md), sin dependencias, se borra el historial y nunca se ejecuta nada. El glosario, las reglas y las HU históricas describen ese mismo sistema.',
  'Si la variable está vacía o el repositorio no responde, se usa la copia incluida en ejemplos/matricula_demo.',
  'Sirve para comprobar que el Asesor encuentra todo lo que afecta un cambio, incluso lo que la historia no menciona. Los escenarios de prueba están en docs/evaluacion-asesor-tecnico.md.',
];

// Paleta: cada color es una variable de src/styles/_theme.scss con su valor en modo claro y oscuro.
export const PALETA_COLOR = [
  { nombre: 'Navegación', variable: '--color-nav-bg', claro: '#1E1530', oscuro: '#0B0910', uso: 'Barra lateral, barra superior en móvil y botón de ayuda.' },
  { nombre: 'Acción principal', variable: '--color-primary', claro: '#6F3FA0', oscuro: '#7C4DB3', uso: 'Un botón principal por pantalla, lo activo y el foco.' },
  { nombre: 'Atención', variable: '--color-brand', claro: '#F36C21', oscuro: '#F36C21', uso: 'Solo el logotipo y lo que espera una decisión. Nunca texto ni botones.' },
  { nombre: 'Fondo', variable: '--color-bg', claro: '#F6F7F9', oscuro: '#0F0D14', uso: 'Fondo de la página.' },
  { nombre: 'Superficie', variable: '--color-surface', claro: '#FFFFFF', oscuro: '#17141E', uso: 'Tarjetas, tablas y formularios, con borde fino.' },
  { nombre: 'Texto', variable: '--color-text-primary', claro: '#111827', oscuro: '#ECEAF0', uso: 'Títulos y texto; el secundario y el tenue son grises más claros.' },
  { nombre: 'Éxito', variable: '--color-success', claro: '#1F6B33', oscuro: '#6EBE78', uso: 'Aprobada, atendido.' },
  { nombre: 'Advertencia', variable: '--color-warning', claro: '#9A4A0B', oscuro: '#F59E0B', uso: 'Espera a Negocio, dependencias.' },
  { nombre: 'Peligro', variable: '--color-danger', claro: '#B42318', oscuro: '#E5675E', uso: 'Rechazada, eliminar, errores.' },
];

export const TIPOGRAFIA_DISENO = [
  { titulo: 'Inter', texto: 'Toda la interfaz, en pesos 400, 500 y 600. Neutra y profesional, la misma base que usan sistemas empresariales como el de Atlassian.' },
  { titulo: 'IBM Plex Mono', texto: 'Códigos y valores técnicos, por ejemplo HU-POL-014 o LEC-003.' },
  { titulo: 'Escala', texto: 'Título de página de 26 px en peso 600; secciones de 17 a 18 px; texto de 14 a 16 px (16 px en móvil); etiquetas de 13 px y metadatos de 12 px. Sin pesos 700 u 800 ni serifas.' },
  { titulo: 'Reglas', texto: 'Mayúscula solo al inicio de la oración, contraste AA en todo el texto y los estados siempre con texto, no solo con color.' },
];

export const DISPOSITIVO_DISENO = [
  { titulo: 'Web', texto: 'Barra lateral de 272 px con el menú, la persona y el cambio de tema; contenido de hasta 1200 px. Seguridad y Mantenimiento se despliegan con sus opciones, y la pantalla muestra su ruta: Mantenimiento › Pruebas automatizadas. El menú nunca pasa de dos niveles.' },
  { titulo: 'Tablet', texto: 'La barra queda en íconos de 72 px, con nombre accesible y texto emergente. Mantenimiento abre un panel al lado con sus opciones.' },
  { titulo: 'Móvil', texto: 'Barra superior con la marca y la sesión; abajo, Inicio, Avisos, Historias y «Más», que abre una hoja con Mantenimiento y Ayuda. Una columna y botones de 44 px.' },
  { titulo: 'Modo claro y oscuro', texto: 'Lo elige la persona; cada color tiene su par oscuro con contraste AA.' },
];

export const PRINCIPIO_ARQUITECTURA = [
  { titulo: 'Lo que cambia seguido se declara', texto: 'Agentes, pantallas e intervenciones humanas se agregan con una declaración en un registro. El código genérico lee ese registro: agregar algo no obliga a tocar varios archivos.' },
  { titulo: 'Una carpeta por agente', texto: 'Todo lo de un agente vive junto: su definición (herramientas y permisos), sus instrucciones, su servidor de herramientas y su implementación.' },
  { titulo: 'Capas separadas', texto: 'La interfaz, la orquestación del flujo, los agentes, las herramientas y los datos tienen responsabilidades distintas y se comunican por contratos.' },
  { titulo: 'Contratos tipados', texto: 'Cada entrada y salida entre agentes y capas tiene un formato validado. Si un agente responde algo que no cumple su contrato, se le pide corregirlo y, si no puede, el flujo se detiene sin dar por buena la respuesta.' },
  { titulo: 'Barandas automáticas', texto: 'Pruebas de estructura verifican que cada agente tenga todas sus piezas y que la configuración coincida con el registro. Si alguien olvida algo, la prueba lo dice antes de llegar a producción.' },
];

export const CAPA_ARQUITECTURA = [
  { titulo: 'Interfaz (React)', texto: 'Pantallas por funcionalidad. Las rutas y el menú salen de un registro único; el asistente separa su controlador de las vistas de cada paso; los formularios de intervención humana salen de otro registro según lo que pida el flujo.' },
  { titulo: 'API (FastAPI)', texto: 'Recibe las solicitudes, valida los datos y expone el estado del flujo sin detalles internos.' },
  { titulo: 'Orquestación (LangGraph)', texto: 'El flujo se declara como una tabla de pasos (qué agente actúa y a dónde sigue), con pausas para las decisiones de las personas y puntos de control para retomar.' },
  { titulo: 'Equipo de agentes', texto: 'Una carpeta por agente y una clase base con el ciclo común: planificar, consultar herramientas, responder y corregir si hace falta. Cada agente solo aporta lo propio.' },
  { titulo: 'Herramientas (MCP) y conocimiento (RAG)', texto: 'Herramientas de solo lectura por agente, sobre el conocimiento en Azure AI Search y el repositorio de código.' },
  { titulo: 'Datos', texto: 'Base de datos con las HU, el Repositorio de HU aprobadas, las lecciones y los flujos en proceso.' },
];

export const CAMBIO_ARQUITECTURA = [
  { titulo: 'Agregar una pantalla', texto: 'Se crea su componente y se agrega una entrada en el registro de pantallas. Si va en el menú, la entrada lo indica. No se tocan las rutas ni el menú a mano.' },
  { titulo: 'Agregar un agente', texto: 'Se crea su carpeta con su definición, instrucciones, servidor de herramientas e implementación sobre la clase base y se agrega su paso a la tabla del flujo, que se valida sola antes de arrancar. Sus permisos, herramientas y servidor salen solos de la definición.' },
  { titulo: 'Proteger una funcionalidad nueva', texto: 'Se agrega su acción al catálogo (con el nombre que leerá la persona) y la ruta del servicio la declara. Aparece sola en Mantenimiento para asignarla a los roles, y una prueba falla si una ruta queda sin acción.' },
  { titulo: 'Agregar un paso al asistente', texto: 'El asistente separa la lógica (un controlador) de las vistas (un componente por paso). Un paso nuevo es su vista y una entrada en el registro de pasos; el indicador de pasos se actualiza solo.' },
  { titulo: 'Darle una herramienta a un agente', texto: 'Se agrega a la lista de herramientas de su definición. Ningún otro agente la recibe.' },
  { titulo: 'Agregar una decisión humana', texto: 'El agente pausa el flujo con un tipo de intervención y la interfaz muestra el formulario que el registro de intervenciones asocia a ese tipo.' },
  { titulo: 'Cambiar lo que dice un agente', texto: 'Se edita su archivo de instrucciones y se sube su versión, que queda registrada en cada respuesta.' },
];

export const PRODUCCION_ARQUITECTURA = [
  'Diseño: paleta de colores y tipografía documentadas, con comportamiento definido en web, tablet y móvil, en modo claro y oscuro. Las pruebas impiden que un cambio funcional las altere.',
  'Persistencia: cada pausa del flujo se guarda en la base de datos; se puede retomar otro día o después de un reinicio del servidor.',
  'Observabilidad: pantalla propia con alertas (costo alto, pasos lentos, fallos, cuota, costo no exacto), latencia por agente y por fuente MCP y el estado de cada traza; trazas en Application Insights agrupadas por historia; registros estructurados que no guardan lo que genera el modelo ni datos personales.',
  'Tope de gasto (kill-switch financiero): por historia y por mes; al alcanzarlo el flujo se detiene y una persona decide (modo manual o subir el tope). Es supervisión humana por excepción.',
  'Model router: los agentes con tareas acotadas usan un modelo liviano y escalan al principal si falla.',
  'Escalado por baja confianza: cada agente dice qué tan seguro está; bajo su umbral explica el motivo y una persona decide si se continúa, se repite el paso o se sigue a mano. Todo queda registrado.',
  'Gobernanza: la ficha de cada agente, la política de uso aceptable y el mapa de amenazas están en Ayuda › Gobernanza.',
  'Costo medible: tokens y costo de cada llamada al modelo, por historia y por agente; se sabe cuánto cuesta crear o cambiar una historia.',
  'Agentes en segundo plano: la API responde al instante, los flujos esperan en una cola (2 a la vez) y el avance se ve en vivo (SSE, con respaldo por consulta). Nadie tiene que quedarse mirando la pantalla.',
  'Resiliencia: presupuesto de tokens por agente, reintentos automáticos solo para fallos pasajeros, un tiempo máximo para dejar de insistir, aviso a quien creó la historia y fiabilidad por agente en Consumo del modelo.',
  'Secretos: ninguno en el código; las sesiones se firman con SESION_SECRETO propio, el token de GitHub avisa 14 días antes de vencer y las acciones de los workflows están fijadas por su commit.',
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
