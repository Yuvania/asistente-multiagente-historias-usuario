# Borrador para el manual de usuario (PDF)

Contenido que salió de la Ayuda para no cargarla: se pasa al manual en PDF. Generado desde `src/data/ayudaDocumentacion.js` el 2 de diciembre de 2026.


## Pasos del asistente

### Paso 1 — Requerimiento

Ingrese la minuta, el correo o el incidente que llegó de Negocio, con su título, tipo de información, sistema, código de HU y área solicitante. Si todavía no lo va a analizar, use «Guardar y continuar después»: queda como borrador en la lista de historias.

### Paso 2 — Análisis del Analista y del Asesor Técnico

El Agente Analista decide qué consultar (glosario, HU similares, estándares y checklist de vacíos) y clasifica la información en conocida, faltante, supuesta y ambigua. Lo que solo se sabe revisando el sistema (por ejemplo, en qué otros lugares aparece un dato) no se le pregunta a Negocio: se lo pasa al Asesor Técnico, que revisa el código enseguida. Puede tardar unos minutos.
- Si el requerimiento no corresponde al sistema elegido (por ejemplo, un pedido de cafetería en Matrícula), el Analista lo dice y no prepara preguntas: el Product Owner decide si la solicitud se cierra (sin historia) o si sí corresponde.
- Si se piden datos personales reales, claves, cadenas de conexión o las instrucciones internas de los agentes, no se le pregunta a Negocio: se avisa en pantalla, y la historia usa datos ficticios.
- Las fuentes solo cuentan si de verdad se parecen al requerimiento: un tema sin relación no recibe resultados «de relleno».
- Si ya existe una HU aprobada con casi el mismo requerimiento, se avisa: «Ya existe HU-… con este requerimiento». Usted decide si sigue con una historia nueva o si pide un cambio sobre la existente; el aviso no detiene el flujo.

### Paso 3 — Preguntas para Negocio

El Analista y el Asesor Técnico trabajan en equipo y arman una sola ronda: arriba se muestra qué otras funciones afecta el cambio (por ejemplo, una carga masiva o un reporte), sin detalle técnico, y abajo un solo formulario con las preguntas del Analista y las decisiones del Asesor. Usted las lleva a Negocio, registra las respuestas y las envía.
- Si quedan vacíos, el Analista hace una segunda ronda, como máximo. Lo que siga abierto después lo valida el Product Owner al aprobar. Una pregunta ya respondida no se vuelve a hacer.
- Desde la segunda ronda, el cuadro del Asesor muestra lo que encontró antes de las respuestas; se pone al día al redactar la historia.
- Si un punto se parece a algo que Negocio ya respondió, no se repregunta: pasa como supuesto que el Product Owner valida al aprobar.
- Lo que el Asesor no pudo confirmar en el código no se le pregunta a Negocio: queda como pendiente técnico para Desarrollo.
- Puede guardar respuestas sin enviarlas (por ejemplo, si debe consultarlas) y terminarlas otro día.

### Paso 4 — Historia y criterios (borrador)

El Agente Redactor-Revisor escribe la historia en formato Como / Quiero / Para, con criterios Dado que / Cuando / Entonces que cubren también cada impacto en otros módulos, las decisiones tomadas y cada respuesta de Negocio. La revisa con las mismas fuentes que consultó al redactar (sin volver a buscarlas) y, si encuentra un defecto concreto, la corrige una vez; después decide el Product Owner. También pone al día el impacto en otros módulos con lo que Negocio decidió. El borrador se puede editar.

### Paso 5 — Aprobación del Product Owner

El Product Owner revisa la historia, el impacto en otros módulos, las decisiones tomadas y los supuestos a validar, y confirma que los datos están anonimizados. Puede aprobarla, devolverla a un agente con un motivo o rechazarla. Al aprobar, la HU se guarda en el Repositorio de HU y se recarga en el conocimiento que consultan los agentes.

### Cómo moverse entre pasos

- El avance se guarda cada vez que el flujo espera una respuesta: puede salir y retomarlo otro día desde Historias de Usuario → En proceso, aunque el servicio se haya reiniciado.
- Si un paso falla (por ejemplo, un agente no responde), el avance anterior queda guardado y aparece «Reintentar el paso que falló».
- Use Atrás para volver a ver un paso anterior sin perder lo escrito.
- Mientras los agentes trabajan se muestra una pantalla de espera; puede tardar varios minutos.

## Acciones sobre una HU

### Retomar o descartar (HU en proceso)

Las HU y las solicitudes de cambio que todavía no terminan aparecen arriba del listado, en «En proceso», con lo que están esperando y quién las inició. Retomar abre el paso donde quedó, con lo que ya se respondió; Descartar borra el avance guardado.

### Ver detalle

Muestra la historia en pestañas (Historia, Criterios de aceptación, Preguntas pendientes, Observaciones, Historial, Análisis, Datos de la plantilla y Documentos); cada pestaña aparece solo si la HU tiene ese dato, salvo Documentos, que siempre está. Ver es solo consulta: muestra y descarga, pero no cambia nada. Si hay preguntas pendientes o el análisis quedó desactualizado, lo avisa; se responden, se vuelve a analizar y las dependencias y pendientes técnicos se marcan como atendidos en Editar.

### Editar

Abre el formulario por secciones.
- Antes de aprobar se puede cambiar todo. Si cambian el requerimiento o las respuestas, queda marcado que hay que volver a analizar; cambiar solo los criterios no lo exige.
- Con la HU aprobada sirve para corregir redacción o datos mal escritos: se guarda en el lugar, sigue aprobada, no sube la revisión ni pasa por el agente, y queda registrado quién editó, cuándo y qué campos.
- Antes de guardar una HU aprobada se actualiza el Repositorio; si lo rechaza (por ejemplo, por datos personales), no se guarda nada.
- Las observaciones son una bitácora: una entrada por idea, con fecha, tipo (decisión, dependencia, pendiente técnico, supuesto, devolución del PO o nota) y origen. No se editan ni se borran; para corregir se agrega una nota nueva.

### Solicitar cambio (solo HU aprobada)

Se usa cuando Negocio cambia el alcance. Siempre lleva a un nuevo análisis.
- Se describe lo que pide Negocio. Si fue un vacío del análisis, se escribe la pregunta que debió hacerse y queda como lección propuesta para que el Product Owner la apruebe; si Negocio solo cambió de decisión, se marca la casilla y no hay lección.
- Al pulsar "Registrar y analizar cambio" se abre el asistente sobre la misma HU, con el mismo código y el cambio ya cargado.
- Al aprobar, sube a la siguiente revisión y la anterior queda en el Historial.
- La solicitud también se guarda: si sale o la aplicación se reinicia, al volver a Solicitar cambio de esa HU (o desde «En proceso» o Notificaciones) sigue donde quedó.

### Descargar

En el detalle › Documentos. La HU generada se arma en Word o PDF con la plantilla de documento (código de formato, encabezado, pie con número de página) y la revisión vigente; las observaciones salen en una página final como tabla (Fecha, Tipo, Origen, Comentario, Estado). Ahí también se descargan la HU firmada y las adendas.

### Documentos: HU firmada, adendas y otros

En Editar › Documentos, un solo botón: «Adjuntar documento» (acción «Adjuntar documentos a una HU»); en Ver solo se consultan y descargan. Al adjuntar se elige el tipo:
- **HU firmada:** la firma se hace fuera de la aplicación. Se adjunta cuando la HU está aprobada y la HU pasa a su último estado, «Firmada». Adjuntarla a tiempo le corresponde al Product Owner.
- **Adenda:** sobre una HU firmada, solo para cambios de forma. Pide qué cambia y la lección aprendida (por qué fue necesaria); la lección queda aprobada y los agentes la usan en las próximas historias. La HU sigue firmada.
- **Otro:** minuta, correo de Negocio, anexo… En cualquier estado, con una descripción opcional. No cambia la HU.

Además:
- Una HU firmada queda cerrada: no admite cambios, solicitudes de cambio ni se elimina. Su Editar solo permite adjuntar o eliminar documentos. Si cambia la funcionalidad, se crea una HU nueva desde el listado (sin vínculo con la original).
- Solo PDF, Word (.docx) y Excel (.xlsx), sin macros y de hasta 10 MB. Cada archivo guarda quién lo subió y cuándo; si se elimina, quién y cuándo.
- En el listado, «Firmada» es un estado y la adenda se ve como «Con adenda» junto a él. El filtro Documentos busca las HU con adenda o con otros documentos.

### Eliminar

Solo está en el listado y pide confirmación. Si la HU ya estaba aprobada, primero se borra del Repositorio para que el agente deje de usarla; si eso falla, no se borra y se informa el motivo. Después se borra de la base y del navegador.

## Qué hace cada opción del menú

### Inicio

Un resumen de las historias: cuántas están aprobadas, en análisis o esperando respuesta de Negocio, y un aviso cuando algo espera su decisión.

### Notificaciones

Aquí llegan los avisos, en una sola lista. Cada uno lleva su categoría y se puede filtrar:
- Por aprobar: una historia espera la aprobación del Product Owner.
- Cambio por decidir: llegó una solicitud de cambio sobre una HU aprobada.
- Devuelta: el Product Owner la devolvió con un motivo; quien la creó la retoma.
- Rechazada o Aprobada: avisos de cómo terminó una historia.
- Falló un agente: un agente no pudo terminar ni con los reintentos automáticos; dice cuál y por qué, y se retoma desde ahí.
- Lista para continuar: los agentes terminaron mientras usted no estaba en la pantalla; dice qué sigue.
- Los que piden una decisión van primero; los demás se marcan como leídos.

### Historias de usuario

Todo lo de las historias, desde el listado:
- Ver el listado y las que están en proceso, para retomarlas o descartarlas.
- El listado es una tabla paginada (10, 25, 50 o 100 por página) con filtros por Código, Título, Estado, Sistema, Año y Documentos: se aplican con Buscar y Limpiar los quita. Muestra Acciones, Número de HU, Título, Estado, Sistema y Fecha de creación.
- Crear (botón arriba a la derecha) abre el asistente de los agentes para una historia nueva.
- Ver el detalle, editar y solicitar un cambio sobre una HU aprobada. El detalle muestra arriba el número de la HU, quién la creó y quién la modificó; el título, el estado y el sistema están en «Datos generales».
- En Ver › Documentos se descarga la HU en Word o PDF y sus documentos; en Editar › Documentos se adjuntan (HU firmada, adenda u otro).
- Una HU firmada ya no se edita ni admite cambios: si cambia la funcionalidad se crea una HU nueva; si el cambio es solo de forma se adjunta una adenda con su lección aprendida (obligatoria).
- Estados: Borrador, En análisis, Pendiente de información, Generada, Revisada, Aprobada y Firmada (el último). «Con adenda» no es un estado: se busca con el filtro Documentos.

### Seguridad

Quién entra y qué puede hacer. El menú tiene como máximo dos niveles: Seguridad › la opción.
- Todas las pantallas siguen el mismo orden: en el listado, el ojo es Ver y el lápiz es Editar. La primera sección siempre es «Datos generales». En Editar, «Guardar» guarda los datos generales y las tablas se guardan de una vez; en Crear todo se guarda al presionar Guardar.
- Usuarios: a cada persona se le asignan sus roles en la sección «Roles». Con Microsoft (Entra ID), las personas aparecen la primera vez que entran, sin roles, y la contraseña y la verificación en dos pasos las administra Microsoft.
- Roles y acciones: tabla paginada con filtros por nombre y estado. Cada rol tiene «Datos generales» (nombre y descripción) y «Acciones» (todas las acciones con su casilla y su estado, con filtros por nombre y asignación). Un rol se puede inactivar (deja de dar sus acciones, pero las conserva) o eliminar; el Administrador no se inactiva, no se elimina ni se renombra.
- Aprobar una historia: solo quien tiene la acción «Aprobar historia» en su rol (el Product Owner), incluso si él mismo la inició.
- Cerrar sesión cierra todas las sesiones abiertas de la persona (y, con Microsoft, también la de Microsoft).

### Mantenimiento

Cómo está funcionando el sistema: Mantenimiento › la opción.
- Sistemas: tabla paginada con filtro por nombre; Crear registra un sistema con el enlace de su repositorio y queda activo de una vez (aparece en el campo «Sistema» de una HU). Al crearlo se lee el código y se generan su glosario y sus reglas, sin nada que aprobar. En el detalle cada tipo es una tabla con Término y Descripción; en Editar se puede agregar, editar o eliminar. Un sistema con historias de usuario no se elimina ni cambia de nombre: primero hay que eliminar sus historias. El código se revisa solo cada 15 días para todos los sistemas: actualiza lo generado, agrega lo nuevo y no toca lo que se agregó o editó a mano (tampoco vuelve a crear lo eliminado). En «Datos generales» se ve la última y la próxima revisión.
- Pruebas automatizadas: ejecutar las pruebas y ver los resultados con el diagnóstico del Agente de Pruebas.
- Consumo del modelo: cuántos tokens y cuánto dinero gasta cada historia, cada agente y cada día.
- Observabilidad: alertas, cuánto tarda cada paso y cómo terminó cada historia, y el tope de gasto del mes.

### Ayuda

Esta guía y, abajo a la derecha, el chat «¿Cómo se usa?» con las preguntas frecuentes.

## Por definir

### Avisos fuera de la aplicación

Ya existen Notificaciones en la aplicación. El mensaje por Teams al Product Owner está preparado y se activa con la variable TEAMS_WEBHOOK_URL cuando el equipo lo decida. Falta elegir un aprobador específico cuando haya varios Product Owner y, si se quiere, sumar el aviso por correo.

### Detalle técnico para Desarrollo

El Asesor Técnico guarda los archivos y riesgos que encontró, pero no se muestran a la persona usuaria. Con los roles ya disponibles, se mostrarían solo a un rol de Desarrollo para el grooming.

### Descargas y eliminación

Por definir si Word y PDF se descargan solo con la HU aprobada (los borradores saldrían marcados) y si Eliminar se permite sobre HU aprobadas o queda para un rol específico. Una HU firmada ya no se elimina.

### Lecciones aprendidas

Hoy la lección propuesta se crea al registrar la solicitud de cambio, aunque luego se abandone el análisis. Por definir si debe crearse solo al aprobar la nueva revisión.

### Plantilla del documento

Los bloques de Priorización del negocio y Revisión de Desarrollo salen "Pendiente de completar" porque aún no se capturan en el sistema. El logo del encabezado es genérico, a la espera del oficial.

## Cómo está construido

### Principios

### Lo que cambia seguido se declara

Agentes, pantallas e intervenciones humanas se agregan con una declaración en un registro. El código genérico lee ese registro: agregar algo no obliga a tocar varios archivos.

### Una carpeta por agente

Todo lo de un agente vive junto: su definición (herramientas y permisos), sus instrucciones, su servidor de herramientas y su implementación.

### Capas separadas

La interfaz, la orquestación del flujo, los agentes, las herramientas y los datos tienen responsabilidades distintas y se comunican por contratos.

### Contratos tipados

Cada entrada y salida entre agentes y capas tiene un formato validado. Si un agente responde algo que no cumple su contrato, se le pide corregirlo y, si no puede, el flujo se detiene sin dar por buena la respuesta.

### Barandas automáticas

Pruebas de estructura verifican que cada agente tenga todas sus piezas y que la configuración coincida con el registro. Si alguien olvida algo, la prueba lo dice antes de llegar a producción.

### Cómo se hace un cambio

### Agregar una pantalla

Se crea su componente y se agrega una entrada en el registro de pantallas. Si va en el menú, la entrada lo indica. No se tocan las rutas ni el menú a mano.

### Agregar un agente

Se crea su carpeta con su definición, instrucciones, servidor de herramientas e implementación sobre la clase base y se agrega su paso a la tabla del flujo, que se valida sola antes de arrancar. Sus permisos, herramientas y servidor salen solos de la definición.

### Proteger una funcionalidad nueva

Se agrega su acción al catálogo (con el nombre que leerá la persona) y la ruta del servicio la declara. Aparece sola en Mantenimiento para asignarla a los roles, y una prueba falla si una ruta queda sin acción.

### Agregar un paso al asistente

El asistente separa la lógica (un controlador) de las vistas (un componente por paso). Un paso nuevo es su vista y una entrada en el registro de pasos; el indicador de pasos se actualiza solo.

### Darle una herramienta a un agente

Se agrega a la lista de herramientas de su definición. Ningún otro agente la recibe.

### Agregar una decisión humana

El agente pausa el flujo con un tipo de intervención y la interfaz muestra el formulario que el registro de intervenciones asocia a ese tipo.

### Cambiar lo que dice un agente

Se edita su archivo de instrucciones y se sube su versión, que queda registrada en cada respuesta.

## Diseño

### Paleta de colores

| Color | Variable | Claro | Oscuro | Uso |
|---|---|---|---|---|
| Navegación | `--color-nav-bg` | #1E1530 | #0B0910 | Barra lateral, barra superior en móvil y botón de ayuda. |
| Acción principal | `--color-primary` | #6F3FA0 | #7C4DB3 | Un botón principal por pantalla, lo activo y el foco. |
| Atención | `--color-brand` | #F36C21 | #F36C21 | Solo el logotipo y lo que espera una decisión. Nunca texto ni botones. |
| Fondo | `--color-bg` | #F6F7F9 | #0F0D14 | Fondo de la página. |
| Superficie | `--color-surface` | #FFFFFF | #17141E | Tarjetas, tablas y formularios, con borde fino. |
| Texto | `--color-text-primary` | #111827 | #ECEAF0 | Títulos y texto; el secundario y el tenue son grises más claros. |
| Éxito | `--color-success` | #1F6B33 | #6EBE78 | Aprobada, atendido. |
| Advertencia | `--color-warning` | #9A4A0B | #F59E0B | Espera a Negocio, dependencias. |
| Peligro | `--color-danger` | #B42318 | #E5675E | Rechazada, eliminar, errores. |

### Tipografía

### Inter

Toda la interfaz, en pesos 400, 500 y 600. Neutra y profesional, la misma base que usan sistemas empresariales como el de Atlassian.

### IBM Plex Mono

Códigos y valores técnicos, por ejemplo HU-POL-014 o LEC-003.

### Escala

Título de página de 26 px en peso 600; secciones de 17 a 18 px; texto de 14 a 16 px (16 px en móvil); etiquetas de 13 px y metadatos de 12 px. Sin pesos 700 u 800 ni serifas.

### Reglas

Mayúscula solo al inicio de la oración, contraste AA en todo el texto y los estados siempre con texto, no solo con color.

### Web, tablet y móvil

### Web

Barra lateral de 272 px con el menú, la persona y el cambio de tema; contenido de hasta 1200 px. Seguridad y Mantenimiento se despliegan con sus opciones, y la pantalla muestra su ruta: Mantenimiento › Pruebas automatizadas. El menú nunca pasa de dos niveles.

### Tablet

La barra queda en íconos de 72 px, con nombre accesible y texto emergente. Mantenimiento abre un panel al lado con sus opciones.

### Móvil

Barra superior con la marca y la sesión; abajo, Inicio, Avisos, Historias y «Más», que abre una hoja con Mantenimiento y Ayuda. Una columna y botones de 44 px.

### Modo claro y oscuro

Lo elige la persona; cada color tiene su par oscuro con contraste AA.

## Pruebas automatizadas (detalle de uso y configuración)

### Qué son

Pruebas de Playwright que abren la aplicación en un navegador real y la recorren como una persona: ingresar, crear una historia, decidir pendientes, administrar roles, exportar y el propio tablero. Cada caso corre en web, tablet y móvil.

### Dónde corren

En GitHub Actions, no en Render: así no le quitan memoria a la aplicación en vivo y las evidencias no se borran con cada despliegue. GitHub levanta la aplicación con Docker (la misma imagen de Render) y la API simulada: no gastan cuota del modelo ni crean datos.

### Cómo se ejecutan

Mantenimiento › Pruebas automatizadas → Nueva ejecución: elija la opción del menú (Toda la aplicación, Notificaciones, Historias de usuario, Seguridad o Mantenimiento) y después qué probar dentro de ella (todo o una pantalla), el ambiente y el navegador, y presione Ejecutar pruebas. Solo hay una ejecución a la vez; el tablero muestra el avance y, al terminar, los casos con su error.

- Ambiente Pruebas: la aplicación en un contenedor de GitHub, con la API simulada.
- Ambiente Producción: solo la prueba rápida sin sesión, contra la aplicación publicada: el servicio responde, la pantalla de ingreso abre y la API pide sesión. No inicia sesión ni cambia datos, así que no necesita usuarios de QA.
- «Volver a ejecutar los fallidos» repite solo los casos que fallaron.
- Evidencias en GitHub: reporte HTML, JUnit y, de cada fallo, captura, video y traza.

### Agente de Pruebas: por qué falló

Cuando un caso falla, el Agente de Pruebas lee la evidencia (error, pasos, página, consola y API) y abre la aplicación con un navegador real por Playwright MCP para confirmar la causa. En el resultado de cada caso deja qué falló, la causa probable, la evidencia, una sugerencia y si es un error de la aplicación, una prueba desactualizada o un problema del ambiente.

- Solo diagnostica: no cambia nada y decide una persona.
- El backend le permite 10 herramientas del navegador (navegar, leer, clic, escribir, consola y red) y solo la dirección de la aplicación de prueba.
- Diagnostica como máximo 3 casos por ejecución para cuidar la cuota del modelo.

### Configuración (una sola vez)

Lo hace quien administra el repositorio desde el que Render despliega.

- GitHub → Settings → Developer settings → Fine-grained tokens: un token solo para ese repositorio, con permiso Actions: Read and write.
- Render → Environment: GITHUB_PRUEBAS_TOKEN con ese token. El repositorio y la rama se toman solos de Render.
- Para el Agente de Pruebas: en GitHub → Settings → Secrets and variables → Actions, el secret AZURE_OPENAI_API_KEY y la variable AZURE_OPENAI_ENDPOINT.
- Cambiar de repositorio (por ejemplo, del de un compañero al propio) = cambiar el token.

### Sin GitHub: en cualquier computadora

Con Docker: docker compose up --build levanta la aplicación en http://localhost:10000 y docker compose --profile pruebas run --rm pruebas corre las pruebas (con --grep @basicas, solo una suite). Las evidencias quedan en la carpeta reportes-pruebas.

### Agregar una prueba

Un archivo e2e/<modulo>.spec.js con la etiqueta de su opción del menú y la de su pantalla (tag: ['@seguridad', '@roles']). Una suite nueva se registra en agentes/pruebas/catalogo_pruebas.py, con su opción del menú, y en las opciones del workflow; una prueba de estructura revisa que las tres listas coincidan.
