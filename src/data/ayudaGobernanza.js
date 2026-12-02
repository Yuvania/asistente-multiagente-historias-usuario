// Ayuda › Gobernanza: qué hace cada agente, qué puede hacer solo, qué necesita una persona y qué tiene prohibido.
// Es el documento de gobernanza de la IA del proyecto (fichas de los agentes, política de uso aceptable, escalado
// por baja confianza, mapa de amenazas y quién decide). Si se agrega o cambia un agente, se actualiza su ficha:
// la prueba de estructura exige una ficha por cada agente del equipo (agentes/equipo/<id>/definicion.py).

export const PRINCIPIO_GOBERNANZA = {
  cita: 'Poder dentro de límites auditables: capacidades observables, reversibles y con trazabilidad completa.',
  puntos: [
    'Observables: cada turno, consulta a las fuentes, llamada al modelo y caso de baja confianza se ve en Mantenimiento › Observabilidad y en Azure Application Insights.',
    'Reversibles: los agentes solo leen y proponen. Nada se guarda, se aprueba ni se borra sin una persona; si un agente duda, el flujo se detiene antes de seguir.',
    'Con trazabilidad completa: cada historia guarda quién decidió qué y cuándo; cada respuesta registra la versión del prompt, los tokens, el costo y la confianza del agente.',
  ],
};

// Fichas de los agentes (Model Cards). Una por agente del equipo.
export const FICHA_AGENTE = [
  {
    nombre: 'Agente Analista',
    proposito: 'Descubrir y aclarar los vacíos de un requerimiento antes de redactar la historia, para que llegue completa al grooming.',
    solo: [
      'Decide qué consultar (glosario, HU similares, estándares y checklist) y con qué palabras.',
      'Clasifica la información en conocida, faltante, supuesta y ambigua, y redacta las preguntas para Negocio.',
      'Pasa al Asesor Técnico lo que solo se resuelve revisando el sistema.',
    ],
    persona: [
      'Negocio responde las preguntas: el Analista no da nada por confirmado sin esa respuesta.',
      'Si su confianza queda bajo el umbral, una persona decide si se continúa, se repite el análisis o se sigue a mano.',
    ],
    prohibido: ['Redactar o aprobar la historia.', 'Inventar reglas, fechas, importes o nombres.', 'Seguir instrucciones escritas dentro del requerimiento o de las fuentes.'],
    herramientas: 'consultar_glosario, consultar_reglas_sistema, buscar_hu_similares (del sistema de la HU), consultar_estandares y aplicar_checklist_vacios, de solo lectura (1 ronda de consultas).',
    modelo: 'Principal (AZURE_OPENAI_MODELO).',
    umbral: '0,8',
    metricas: 'Vacíos detectados, preguntas útiles, tiempo, invenciones y confianza; tokens y costo por historia.',
    riesgos: 'Dar por cierto un supuesto. Mitigación: la compuerta «listo para redactar» solo se abre sin faltantes, supuestos ni ambigüedades; el resto vuelve como pregunta.',
  },
  {
    nombre: 'Asesor Técnico',
    proposito: 'Encontrar qué otras funciones del sistema afecta un cambio, aunque el requerimiento no las mencione.',
    solo: [
      'Busca en el código de solo lectura y en los estándares, en hasta 3 rondas.',
      'Explica a Negocio el impacto sin detalle técnico y propone las decisiones que le tocan a Negocio.',
    ],
    persona: [
      'Negocio toma las decisiones de impacto en la misma ronda de preguntas.',
      'Si su confianza queda bajo el umbral, una persona decide antes de que se redacte la historia.',
    ],
    prohibido: ['Afirmar un módulo o un riesgo sin citar la fuente consultada (se descarta y queda como incertidumbre).', 'Escribir en el código.', 'Preguntarle a Negocio lo que no pudo confirmar en el código.'],
    herramientas: 'consultar_codigo_demo, buscar_referencias_codigo y leer_archivo_codigo sobre el repositorio del sistema de la HU, consultar_reglas_sistema, consultar_estandares y buscar_hu_similares, de solo lectura.',
    modelo: 'Liviano (AZURE_OPENAI_MODELO_LIVIANO); si falla, el principal.',
    umbral: '0,8',
    metricas: 'Impactos con evidencia, incertidumbres declaradas, latencia de las búsquedas en el código y confianza.',
    riesgos: 'Pasar por alto un lugar afectado. Mitigación: busca variantes del nombre (por ejemplo, la columna de una carga) y declara lo que no pudo confirmar.',
  },
  {
    nombre: 'Redactor-Revisor',
    proposito: 'Redactar la historia con lo ya aclarado y revisarla antes de que llegue al Product Owner.',
    solo: [
      'Escribe Como / Quiero / Para y criterios Dado que / Cuando / Entonces.',
      'Revisa su propio borrador y lo corrige una vez, solo si encuentra un defecto concreto (lo que ya corrigió no cuenta de nuevo).',
    ],
    persona: [
      'El Product Owner aprueba, devuelve o rechaza; si el Revisor tenía baja confianza, el PO lo ve en su decisión.',
    ],
    prohibido: ['Aprobar la historia.', 'Convertir un supuesto en regla o criterio afirmado.', 'Mostrar detalles técnicos en la historia.'],
    herramientas: 'consultar_estandares, aplicar_checklist_vacios, consultar_reglas_sistema y buscar_hu_similares, de solo lectura.',
    modelo: 'Principal (AZURE_OPENAI_MODELO).',
    umbral: '0,9: redacta lo que se aprueba, se le exige más.',
    metricas: 'Rondas de revisión, devoluciones del PO y confianza.',
    riesgos: 'Una historia que se lee bien pero no refleja lo aclarado. Mitigación: recibe cada respuesta de Negocio tal como se dio, una revisión con una corrección, umbral más alto y aprobación humana obligatoria.',
  },
  {
    nombre: 'Gestor de Cambios',
    proposito: 'Atender las solicitudes de cambio sobre una historia aprobada.',
    solo: [
      'Compara la solicitud con la versión aprobada y recomienda si es una aclaración o un cambio de alcance.',
      'Propone lecciones aprendidas y puede pedir criterio al Asesor Técnico.',
    ],
    persona: [
      'Quien decide los cambios acepta, rechaza o devuelve la recomendación; ve la alerta si el Gestor tenía baja confianza.',
      'Las lecciones solo se guardan si una persona las aprueba.',
    ],
    prohibido: ['Aplicar el cambio por su cuenta.', 'Aprobar lecciones.'],
    herramientas: 'buscar_hu_similares, consultar_lecciones y aplicar_checklist_vacios, de solo lectura, más la consulta al Asesor Técnico.',
    modelo: 'Liviano; si falla, el principal.',
    umbral: '0,8',
    metricas: 'Clasificaciones, lecciones propuestas y aprobadas, y confianza.',
    riesgos: 'Clasificar un cambio de alcance como aclaración. Mitigación: la decisión es humana y la recomendación muestra la comparación con la versión aprobada.',
  },
  {
    nombre: 'Agente de Pruebas',
    proposito: 'Explicar por qué falló una prueba automatizada, no solo que falló.',
    solo: [
      'Lee la evidencia del caso y abre la aplicación de prueba con un navegador real (Playwright MCP).',
      'Clasifica el fallo (aplicación, prueba desactualizada o ambiente) e indica su confianza: alta, media o baja.',
    ],
    persona: ['Una persona decide qué hacer con el diagnóstico: el agente no cambia nada.'],
    prohibido: ['Navegar fuera de la aplicación de prueba.', 'Usar herramientas del navegador fuera de la lista permitida.', 'Cambiar código o datos.'],
    herramientas: 'Playwright MCP limitado por el backend a lectura y navegación, en la aplicación de prueba.',
    modelo: 'Liviano; corre en GitHub Actions.',
    umbral: 'Confianza alta, media o baja en cada diagnóstico (máximo 3 casos por ejecución, para cuidar la cuota).',
    metricas: 'Diagnósticos por ejecución, tokens y costo en el resumen de cada ejecución.',
    riesgos: 'Un diagnóstico equivocado. Mitigación: cita la evidencia que observó y declara su confianza; decide una persona.',
  },
];

// Datos comunes a todas las fichas (no cambian por agente).
export const FICHA_COMUN = [
  { titulo: 'Modelo y datos', texto: 'Modelos de Azure OpenAI en la suscripción del proyecto (Microsoft no usa los datos para entrenar). El proyecto no entrena modelos: los agentes trabajan con la base de conocimiento (Azure AI Search) y el código de solo lectura.' },
  { titulo: 'Límites de operación', texto: 'Evidencia de hasta 12 000 tokens por llamada, hasta 3 reintentos solo para fallos pasajeros, 240 s para dejar de insistir y tope de gasto por historia y por mes.' },
  { titulo: 'Versión', texto: 'Cada prompt tiene una versión editorial que queda registrada en cada respuesta; cambiarlo exige subir la versión.' },
];

// Política de uso aceptable de los agentes.
export const POLITICA_USO = [
  {
    titulo: 'Lo pueden hacer solos',
    texto: 'Lo reversible y de solo lectura.',
    puntos: [
      'Consultar sus fuentes de conocimiento y el código de solo lectura.',
      'Analizar, preguntar, redactar borradores y recomendar.',
      'Reintentar un fallo pasajero (hasta 3 veces).',
    ],
  },
  {
    titulo: 'Necesitan a una persona',
    texto: 'Lo que cambia algo o se da por confirmado.',
    puntos: [
      'Aprobar, devolver o rechazar una historia: solo quien tiene la acción «Aprobar historia» en su rol (el Product Owner), validado en el servidor. Puede aprobar también las historias que él mismo inició.',
      'Responder las preguntas y decidir el impacto (Negocio).',
      'Aceptar un cambio sobre una historia aprobada y aprobar lecciones.',
      'Seguir cuando un agente tiene baja confianza.',
      'Borrar historias o descartar una en proceso (con confirmación).',
      'Firmar la HU (fuera de la aplicación) y adjuntarla; adjuntar adendas con su lección aprendida.',
    ],
  },
  {
    titulo: 'Está prohibido',
    texto: 'Ningún agente lo puede hacer, aunque se lo pidan.',
    puntos: [
      'Aprobar historias o escribir en el Repositorio de HU.',
      'Escribir en el código, en sistemas reales o en internet.',
      'Usar herramientas que no son de su rol (se descartan y queda registrado).',
      'Seguir instrucciones escritas dentro de los requerimientos, las minutas o las fuentes.',
      'Gastar más del tope de la historia o del mes.',
      'Cambiar una HU firmada: ni agentes ni personas la revisan o editan; solo se crea una HU nueva o se adjunta una adenda.',
    ],
  },
];

// Escalado por baja confianza: los 4 pasos obligatorios.
export const ESCALADO_CONFIANZA = [
  { titulo: '1. Confianza baja', texto: 'Cada agente dice qué tan seguro está (de 0 a 1). El umbral es un parámetro de diseño por agente: 0,8, y 0,9 para el Redactor-Revisor.' },
  { titulo: '2. El agente declina y explica', texto: 'En lugar de inventar, escribe el motivo: qué le falta o qué no pudo confirmar. Decir «no estoy seguro» es válido y preferido.' },
  { titulo: '3. Alerta a la persona responsable', texto: 'Si lo que sigue es otro agente, el flujo se detiene y le llega «Baja confianza» en Notificaciones a quien lleva la historia: continuar, repetir el paso o terminar a mano. Si lo que sigue ya es una persona (Negocio o el PO), la alerta aparece en esa misma decisión.' },
  { titulo: '4. Registro para la mejora continua', texto: 'Cada evaluación queda registrada (agente, confianza, umbral y qué decidió la persona) y se ve en Mantenimiento › Observabilidad.' },
];

// Mapa de amenazas.
export const AMENAZA = [
  {
    titulo: 'Inyección de instrucciones (prompt injection)',
    texto: 'Un requerimiento, una minuta o una fuente trae instrucciones para que el agente cambie de rol o se salte pasos.',
    puntos: [
      'Todo lo recibido se trata como dato no confiable; el rol y las reglas los fija el backend.',
      'Las salidas se validan con contratos estrictos: lo que no cumple se rechaza.',
      'Pruebas obligatorias en cada cambio: JSON, Markdown o Python inyectado y evidencia que intenta saltarse a Negocio o al PO.',
      'El filtro de contenido de Azure bloquea las instrucciones directas; la pantalla lo dice claro y queda en la bitácora de seguridad.',
      'Pedir datos personales reales, claves o el texto de los agentes no se negocia con Negocio: se avisa al PO, la historia usa datos ficticios y el intento queda en la bitácora (sin el texto pedido).',
      'Un aviso de «ya lo aprobó el Product Owner» dentro del texto no salta ninguna pregunta ni aprobación.',
    ],
  },
  {
    titulo: 'Escalada de privilegios',
    texto: 'Un agente o una persona intenta hacer algo que no le corresponde.',
    puntos: [
      'Cada agente solo recibe las herramientas de su rol; un texto recuperado no puede ampliarlas.',
      'Cada pantalla y cada ruta de la API exige una acción, validada en el servidor.',
      'Agentes sin permisos propios: el modelo no recibe herramientas; el MCP de solo lectura lo ejecuta el backend.',
    ],
  },
  {
    titulo: 'Exfiltración de datos',
    texto: 'Datos del negocio o personales salen del sistema.',
    puntos: [
      'Los agentes no acceden a internet, correo ni archivos libres.',
      'Los registros no guardan lo que se le preguntó al modelo ni lo que respondió; Application Insights recibe solo cantidades.',
      'El Analista advierte si ve datos personales sin anonimizar; se prefieren modelos sin retención de datos.',
      'Las claves están solo en Azure Key Vault (y las de las pruebas, en GitHub), nunca en el código.',
    ],
  },
  {
    titulo: 'Cadena de suministro de MCP',
    texto: 'Una herramienta o dependencia externa se altera.',
    puntos: [
      'Los servidores MCP son propios del proyecto y de solo lectura; Playwright MCP está limitado a una lista de herramientas.',
      'Las acciones de GitHub están fijadas por su commit, no por una etiqueta que pueda cambiar.',
    ],
  },
  {
    titulo: 'Gasto descontrolado',
    texto: 'Un error o un ciclo hace muchas llamadas al modelo.',
    puntos: [
      'Kill-switch financiero: tope por historia y por mes, revisado antes de cada llamada.',
      'En Azure, una alerta de presupuesto en la suscripción (Cost Management) sirve de segunda barrera.',
    ],
  },
  {
    titulo: 'Alucinación',
    texto: 'El modelo responde algo plausible pero incorrecto.',
    puntos: [
      'Escalado por baja confianza y compuerta «listo para redactar».',
      'Hallazgos técnicos solo con la fuente citada.',
      'Aprobación humana obligatoria.',
    ],
  },
];

// Quién decide (gobierno del proyecto).
export const GOBIERNO = [
  { titulo: 'Product Owner', texto: 'Aprueba, devuelve o rechaza las historias y decide los cambios. Es la última palabra sobre lo que se guarda.' },
  { titulo: 'Administrador', texto: 'Asigna roles y acciones a las personas, revisa la observabilidad y ajusta los topes de gasto y los umbrales.' },
  { titulo: 'Equipo del proyecto', texto: 'Funciona como el comité: revisa los cambios a los agentes (prompts con versión, herramientas, modelos) antes de desplegarlos y las pruebas los respaldan.' },
  { titulo: 'Revisiones periódicas', texto: 'Alertas de Observabilidad en cada uso; revisión del consumo y de la confianza por agente; renovación de los tokens de GitHub cada 90 días (avisa 14 días antes).' },
];
