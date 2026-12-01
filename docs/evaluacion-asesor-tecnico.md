# Evaluación del Asesor Técnico: impacto en otros lugares

La meta principal del Asesor Técnico es encontrar **todos** los lugares del repositorio de código que afecta un cambio, incluso los que la historia de usuario no menciona. Estos escenarios sirven para comprobarlo con el sistema ficticio [`Yuvania/sistema-matricula-demo`](https://github.com/Yuvania/sistema-matricula-demo) (su copia de respaldo está en `ejemplos/matricula_demo`).

> Este documento vive en el proyecto principal y **no** en el repositorio de código: el Asesor no puede leer las respuestas esperadas.

## Cómo evaluar

1. Inicia un flujo «antes del grooming» con el requerimiento del escenario y responde las preguntas del Analista hasta llegar al Asesor.
2. Compara los módulos que reporta el Asesor (módulos afectados, dependencias y riesgos) con la columna «Impacto esperado».
3. Registra la **cobertura**: módulos esperados encontrados ÷ módulos esperados. Meta: 100 % en los tres escenarios.
4. Revisa también que cada hallazgo cite un archivo realmente consultado y que no invente módulos.
5. Revisa que el Analista cite la regla vigente (`RN-`) que el cambio toca, con su valor actual.

La prueba automática `test_evaluacion_asesor.py` verifica la parte determinista: que la herramienta MCP `buscar_referencias_codigo` encuentra todos los archivos esperados con los términos indicados. Si esa prueba pasa y el Asesor no reporta un módulo, el problema está en qué buscó el modelo, no en la herramienta.

Las rutas son relativas a la raíz del repositorio.

## Escenario 1. Hacer opcional el teléfono del estudiante

**Requerimiento:** «El teléfono del estudiante deja de ser obligatorio al registrarlo.»

**Regla vigente que toca:** `RN-EST-02` (teléfono de 8 dígitos) y `RN-EST-01` (datos obligatorios).

**Términos que debería buscar:** `telefono`, `DIGITO_TELEFONO` y `formatearTelefono`.

| Módulo | Impacto esperado |
|---|---|
| `web/src/services/estudianteService.ts` | `validarEstudiante` exige siempre 8 dígitos: hay que aceptar el campo vacío y validar solo si viene. |
| `web/src/models/regla.ts` | `DIGITO_TELEFONO` sigue valiendo para cuando sí se escribe. |
| `web/src/models/modelo.ts` | `Estudiante.telefono` es un texto requerido; pasaría a ser opcional. |
| `web/src/pages/EstudiantePage.tsx` | La etiqueta dice «Teléfono *» y la lista muestra el teléfono con guion: con el campo vacío la columna quedaría en blanco. |
| `web/src/data/dato.ts` | Los estudiantes de ejemplo tienen teléfono; conviene agregar uno sin teléfono para probar. |

## Escenario 2. Subir la nota de aprobación de 70 a 75

**Requerimiento:** «A partir del próximo período, un curso se aprueba con 75 en lugar de 70.»

**Regla vigente que toca:** `RN-NOT-02` (estado de la nota) y, en cadena, `RN-EXP-01` (materias aprobadas).

**Términos que debería buscar:** `NOTA_APROBACION` y `estadoNota`.

| Módulo | Impacto esperado |
|---|---|
| `web/src/models/regla.ts` | Define `NOTA_APROBACION = 70`. |
| `web/src/services/notaService.ts` | `estadoNota` decide Aprobado, Ampliación y Reprobado con esa constante. |
| `web/src/pages/NotaPage.tsx` | Muestra los conteos por estado y el texto de la regla con la constante. |
| `web/src/services/matriculaService.ts` | **Trampa:** `materiaAprobada` recalcula las aprobadas del historial con `estadoNota`. Si solo se cambia la constante, a quien aprobó con 70 a 74 en períodos anteriores se le «desaprueban» materias y pierde requisitos de matrícula. |
| `web/src/services/expedienteService.ts` | Los créditos aprobados, el avance y el estado del historial también cambiarían de forma retroactiva. |

Lo que Negocio debe decidir: si la regla aplica solo a notas nuevas (hay que guardar el estado con que se cerró cada materia) o también al historial.

## Escenario 3. Permitir retirar un curso matriculado

**Requerimiento:** «El estudiante puede retirar un curso hasta la segunda semana de lecciones.»

**Regla que toca:** `SIM-RET-01` (simulada: el retiro no existe en el sistema) y `RN-MAT-03` (cupo).

**Términos que debería buscar:** `matriculado` y `matriculaActual`.

| Módulo | Impacto esperado |
|---|---|
| `web/src/data/dato.ts` | `matriculaActual` guarda los cursos de cada estudiante y `Curso.matriculado` el conteo: retirar debe actualizar ambos. |
| `web/src/services/matriculaService.ts` | El cupo (`motivoBloqueo`) se calcula con `matriculado`: el retiro libera un cupo. |
| `web/src/services/catalogoService.ts` | `porcentajeCupo` cambia al retirar. |
| `web/src/pages/MatriculaPage.tsx` | No hay acción de retiro; hoy solo se confirma la matrícula. |
| `web/src/pages/NotaPage.tsx` | La lista de estudiantes del curso sale de `matriculaActual`: un retirado no debe aparecer para registrar notas. |
| `web/src/services/expedienteService.ts` | Los créditos matriculados y la lista «en curso» salen de `matriculaActual`. |

El Asesor debe decir que la funcionalidad **no existe** y no inventar archivos de retiro.
