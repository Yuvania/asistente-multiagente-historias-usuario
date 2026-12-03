# Marca «Ciruela corporativa»

Guía de identidad visual de la aplicación. Es la fuente de verdad del diseño: cualquier persona o herramienta de IA que toque la interfaz la sigue. **Cambiar la marca es una decisión del equipo, no de una tarea**; una funcionalidad nueva usa lo que ya está aquí.

Bocetos de referencia (web, tablet, móvil y modo oscuro): lienzo «Bocetos de la marca Ciruela corporativa».

## Propósito

Una herramienta de trabajo que se pueda vender a empresas: seria, ordenada y confiable, con identidad propia. Cada regla tiene un porqué:

| Principio | Qué significa en la pantalla |
|---|---|
| El contenido manda | La navegación (ciruela) retrocede; el contenido va sobre superficies claras. |
| El color comunica | El color marca acciones, estados y lo que espera una decisión; nunca decora. |
| Una acción principal por pantalla | Solo un botón morado relleno por vista; el resto son secundarios. |
| Estructura que se siente, no se ve | Bordes finos de 1 px, sin sombras en tarjetas ni degradados. |
| Accesible por defecto | Contraste AA (4,5:1) en todo el texto, foco visible, objetivos táctiles de 44 px. |

## Colores

Los colores **solo** se definen en `src/styles/_theme.scss`, como variables CSS para modo claro y oscuro. Los componentes usan las variables (`var(--color-…)` o `$color-…` de `_variables.scss`); nunca escriben un hexadecimal. Una prueba de estructura lo verifica.

| Rol | Variable | Claro | Oscuro | Uso |
|---|---|---|---|---|
| Fondo de página | `--color-bg` | `#F6F7F9` | `#0F0D14` | Detrás de todo el contenido. |
| Superficie | `--color-surface` | `#FFFFFF` | `#17141E` | Tarjetas, tablas, formularios. |
| Superficie alterna | `--color-surface-alt` | `#FAFAFB` | `#1B1722` | Encabezados de tabla, zonas secundarias. |
| Texto principal | `--color-text-primary` | `#111827` | `#ECEAF0` | Títulos y texto. |
| Texto secundario | `--color-text-secondary` | `#4B5563` | `#B9B3C4` | Descripciones. |
| Texto tenue | `--color-text-muted` | `#6B7280` | `#9A94A6` | Fechas, ayudas, metadatos. |
| Borde | `--color-border` | `#E5E7EB` | `#2A2533` | Divisores y contornos de 1 px. |
| Borde de campo | `--color-border-dark` | `#9CA3AF` | `#5A5366` | Contorno de campos (3:1). |
| **Morado (primario)** | `--color-primary` | `#6F3FA0` | `#7C4DB3` | Acción principal, elemento activo, foco. |
| Texto morado | `--color-primary-text` | `#6F3FA0` | `#C4A6EA` | Enlaces y texto de acento. |
| **Ciruela (navegación)** | `--color-nav-bg` | `#1E1530` | `#0B0910` | Barra lateral, barra superior móvil, botón de ayuda. |
| **Naranja (marca)** | `--color-brand` | `#F36C21` | `#F36C21` | Logotipo e indicador de lo que espera una decisión. |
| Éxito | `--color-success-*` | `#1F6B33` | `#9FD9A6` | Aprobada, atendido. |
| Advertencia | `--color-warning-*` | `#9A4A0B` | `#F6C177` | Espera a Negocio, dependencias. |
| Peligro | `--color-danger-*` | `#B42318` | `#FF8A82` | Rechazada, eliminar, errores. |

Reglas:
- El **naranja nunca es texto** sobre fondo claro (contraste 3:1) ni fondo de botones; solo el logotipo, el punto de «espera su decisión» y la marca del elemento activo del menú.
- El **morado** relleno es solo para la acción principal. Los demás botones son secundarios (superficie con borde).
- Los **estados** se muestran con su color de significado en una insignia (fondo claro + texto oscuro del mismo tono), nunca solo con color: siempre llevan texto.
- Blanco (`#FFFFFF`) y casi negro (`#1A1A1A`) solo como texto sobre un relleno de color.

## Tipografía

Dos familias, cargadas desde Google Fonts en `index.html` y definidas en `_variables.scss`:

- **Inter** (400, 500 y 600) para toda la interfaz. Es la base de la tipografía de sistemas empresariales como el de Atlassian: neutra, legible y profesional.
- **IBM Plex Mono** (400 y 500) para códigos y valores técnicos: `HU-POL-014`, `LEC-003`, fechas en tablas.

No se usan serifas ni pesos 700 u 800: la jerarquía sale del tamaño y del peso 600.

| Nivel | Tamaño | Peso | Uso |
|---|---|---|---|
| Título de página | 26 px (1,625 rem) | 600, tracking −0,02 em | Un `h1` por pantalla. |
| Título de sección | 17–18 px | 600 | Encabezados de tarjeta y de paso. |
| Subtítulo | 15 px | 600 | Encabezados de bloque. |
| Texto | 14–16 px | 400 | Contenido y campos (16 px en móvil para evitar el zoom de iOS). |
| Etiqueta | 13 px | 500 | Etiquetas de campos, pestañas. |
| Metadato | 12 px | 400–500 | Fechas, insignias, ayudas. |
| Código | 12–13 px | 400 | IBM Plex Mono. |

Mayúsculas solo al inicio de la oración («Nueva historia», no «Nueva Historia»).

## Fondos, espaciado y formas

- Página en `--color-bg`; contenido en tarjetas de `--color-surface` con borde de 1 px.
- Radios: 6 px en controles (botones, campos, insignias de 4 px), 8 px en tarjetas, 12 px en ventanas modales.
- Espaciado en múltiplos de 4: 8, 12, 16, 24 y 32 px. Margen de página de 40 px en web, 24 en tablet y 16 en móvil.
- Sombras solo en elementos flotantes (modales, menús, botón de ayuda).
- Íconos de `lucide-react`, de 16 a 20 px, con trazo; acompañan al texto, no lo reemplazan (salvo en tablet y móvil, donde tienen nombre accesible).

## Componentes

| Componente | Regla |
|---|---|
| Botón principal | `btn btn--primary`: morado relleno, texto blanco, 40 px de alto (44 en táctil). Uno por pantalla. |
| Botón secundario | `btn btn--secondary`: superficie con borde. |
| Botón de peligro | `btn btn--danger`: solo para eliminar o rechazar, siempre con confirmación (`useConfirmacion`). |
| Campos | Siempre con los componentes comunes: `CampoTextoComponent`, `AreaTextoComponent`, `SelectorComponent`, `CasillaComponent` y `CampoArchivoComponent` (todos sobre `CampoFormularioComponent`: etiqueta de 13 px arriba, asterisco si es obligatorio, ayuda y error debajo, conectados al campo para el lector de pantalla). Controles de 40 px, borde `--color-border-dark`. La prueba de estructura no deja escribir `<input>`, `<select>` ni `<textarea>` sueltos. |
| Selectores | `<select className="select">` (o `SelectorComponent`): sin el aspecto nativo, flecha propia en `--color-text-muted`, borde morado al pasar y foco morado. La lista abierta la dibuja el navegador. |
| Desplegables | `<details className="desplegable">` con el contenido en `desplegable__cuerpo`: título de 14 px en 600, flecha propia, 44 px de alto y divisor de 1 px. |
| Listados | `TablaPaginadaComponent` para todo listado que crece (Historias, Roles, Sistemas, acciones de un rol): columna Acciones primero, con íconos; registros por página 10, 25, 50 o 100; paginador «« ‹ 1 2 3 4 5 › »» con la página actual en morado y «Mostrando x–y de z». Lo que no es columna (quién creó, repositorio, fuentes) va en el detalle, en «Datos generales». |
| Filtros | `FiltroBusquedaComponent`: todo espacio de filtros lleva Limpiar y Buscar, centrados debajo de los campos. Los filtros se aplican con Buscar (o Enter), no al escribir. |
| Botón de alta | Se llama **Crear** en todas las pantallas (Historias, Sistemas, Usuarios, Roles) y va arriba a la derecha, en el título. |
| Pantalla de listado | `PaginaListadoComponent`, siempre en este orden: título con Crear, lo propio de la pantalla, aviso, error, filtros y tabla. La pantalla solo pone sus campos de filtro (con `useFiltro`) y sus columnas. |
| Ventanas modales | `ModalComponent`: solo para agregar o editar **una fila** de una tabla dentro de una pantalla (un término, una regla) y para confirmar. Título, X para cerrar (y Escape), cuerpo y pie con Cancelar y la acción principal a la derecha. Pequeña (480 px). Un registro completo nunca se edita en un modal: tiene su pantalla. |
| Detalle | `PaginaDetalleComponent`: `EncabezadoDetalleComponent` (qué es y su nombre o código a la izquierda; a la derecha, quién lo creó y modificó, y Volver), «Cargando» o error, las secciones y, en Editar y Crear, el pie con Cancelar y Guardar. Los datos de solo lectura van en `DatosGeneralesComponent` (lista de etiqueta y valor). |
| Texto de un agente | `contenido-markdown`: títulos de 14 px en 600 (no los tamaños de `h2`), listas alineadas con el texto. |
| Insignias de estado | `badge badge--<estado>`: radio 4, 12 px, peso 500. |
| Tablas | Encabezado en `--color-surface-alt` con texto tenue de 12 px; filas con divisor de 1 px; números tabulares. |
| Avisos | `AlertaComponent` con el color del significado. |
| Modales | `ConfirmacionComponent` (nunca `window.confirm`). |

## Ver, Editar y Crear

El mismo patrón en Historias, Sistemas, Usuarios y Roles:

- **Desde el listado:** el ojo abre **Ver** y el lápiz abre **Editar**. **Crear** usa la misma pantalla que Editar.
- **Ver es solo consulta:** nunca cambia nada (sin adjuntar, marcar, responder ni volver a analizar); solo muestra y descarga. Todo lo que cambia algo está en Editar. Si el registro está cerrado (una HU firmada), Editar muestra todo como Ver y deja editable solo lo que sí se puede cambiar (sus documentos).
- **La pantalla:** encabezado y menú de secciones numerado a la izquierda. **«1. Datos generales» es siempre la primera sección**; después, las tablas del registro (Glosario, Reglas, Roles, Acciones…).
- **Editar:** «Guardar» guarda solo los Datos generales. Una tabla se guarda de una vez al confirmar su fila (o al marcar su casilla); quitar algo pide confirmación.
- **Crear:** todo, tablas incluidas, se guarda solo al presionar Guardar.
- **Volver o Cancelar** llevan al listado; Atrás del navegador también.
- **Formularios:** el `<form>` envuelve solo la sección de Datos generales y el botón Guardar del pie lo envía con `form="…"`. Así los filtros y modales de las tablas no quedan anidados dentro de otro formulario.

La prueba de estructura revisa que toda pantalla con secciones empiece por «Datos generales».

## Web, tablet y móvil

La estructura está en `src/styles/_layout.scss` (`.barra-lateral`) y se adapta sola; las pantallas no hacen nada especial.

| Tamaño | Navegación | Contenido |
|---|---|---|
| **Web** (más de 1024 px) | Barra lateral ciruela de 272 px (opciones de 44 px, letra de 15,5 px e íconos de 20 px) con logotipo, menú con texto y, abajo, la persona y el cambio de tema. Los grupos (Seguridad y Mantenimiento) se despliegan con sus opciones, sin títulos de sección; la opción activa lleva el punto naranja. | Hasta 1200 px de ancho, margen de 40 px. Dentro de un grupo, arriba del título va la ruta: «Mantenimiento › Pruebas automatizadas». |
| **Tablet** (641–1024 px) | Barra de 72 px solo con íconos; cada enlace conserva su nombre accesible y su texto emergente. Un grupo abre un panel blanco al lado con sus secciones. | Margen de 24 px; las grillas pasan a dos columnas. |
| **Móvil** (hasta 640 px) | Barra superior ciruela con el logotipo y la sesión; abajo, una barra fija con cuatro opciones: Inicio, Avisos, Historias y **Más**. «Más» abre una hoja con los grupos y Ayuda. | Una columna, margen de 16 px; los botones de ayuda flotan sobre la barra inferior. |

El menú tiene seis opciones: **Inicio**, **Notificaciones** (una sola lista con la categoría de cada notificación y filtros), **Historias de usuario** (el listado tiene el botón «Nueva historia»), **Seguridad** (Usuarios, Roles y acciones), **Mantenimiento** (Pruebas automatizadas, Consumo del modelo, Observabilidad) y **Ayuda**.

Una opción de menú nueva necesita `etiqueta` y `corta` (máximo 9 letras) en `src/config/rutas.jsx`. Solo las marcadas `barraMovil` van en la barra inferior del móvil; el resto va en «Más». Lo que es de administrar va en un grupo, no suelto.

## Modo claro y oscuro

El tema lo elige la persona (botón de luna o sol en la barra) y se guarda en el navegador. Todos los colores tienen su par oscuro en `_theme.scss`; en oscuro, el morado y los estados se aclaran para mantener el contraste AA. No hay estilos propios del modo oscuro en los componentes.

## Tono de los textos

Lenguaje de negocio, directo y en segunda persona formal («Revise», «Su decisión»). Verbos en los botones («Nueva historia», «Enviar respuestas», «Confirmar decisión»). Sin detalle técnico para la persona usuaria.

## Cómo hacer un cambio sin romper la marca

- **Pantalla nueva:** use los componentes de `src/components/Comun/` y las clases existentes. No agregue colores ni fuentes.
- **Necesito un color nuevo:** no se agrega en el componente. Si de verdad hace falta (por ejemplo, un estado nuevo), se agrega como variable en `_theme.scss`, con su par oscuro y su contraste verificado, y se documenta en esta guía.
- **Ajuste de estilo de un componente común:** va en `src/styles/_marca.scss` (se carga después del resto).
- Antes de terminar: `npx vitest run`, `npx vite build` y `pytest` (incluye las pruebas de estructura que vigilan la marca).
