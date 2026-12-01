# Mapa de módulos: Matrícula Demo

Sistema ficticio de matrícula (estudiantes, materias, cursos, profesores, matrícula y notas). Todos los datos son inventados y viven en memoria; no hay base de datos ni integraciones.

Es el punto de partida para saber qué partes del sistema afecta un cambio. El mapa describe módulos, no campos: para saber dónde se usa un campo hay que buscarlo en el código.

## Módulos del frontend (`web/src`)

| Módulo | Responsabilidad | Usa |
|---|---|---|
| `models/modelo.ts` | Tipos: Estudiante, Profesor, Materia, Curso, Nota, RegistroHistorial | — |
| `models/regla.ts` | Reglas de negocio con su valor: período, máximo de créditos, edad mínima, dígitos del teléfono, pesos de la nota, notas de aprobación y ampliación, créditos del plan | — |
| `data/dato.ts` | Datos de ejemplo en memoria (se reemplazan por la API) | `modelo.ts` |
| `services/catalogoService.ts` | Búsquedas de materia, profesor y curso; créditos de un curso; cupo | `dato.ts` |
| `services/estudianteService.ts` | Validación del formulario de estudiante (nombre, correo, teléfono, fecha y edad mínima); formato del teléfono | `regla.ts` |
| `services/notaService.ts` | Cálculo de la nota final y su estado (Aprobado, Ampliación, Reprobado, Pendiente) | `regla.ts` |
| `services/matriculaService.ts` | Materias aprobadas; motivo de bloqueo de un curso (ya aprobada, requisito, cupo); validaciones de la matrícula (estado, créditos, choque de horario, un grupo por materia) | `catalogoService`, `notaService`, `regla.ts` |
| `services/expedienteService.ts` | Promedio ponderado, créditos aprobados y matriculados, avance, historial y próximas materias | `catalogoService`, `matriculaService`, `notaService` |
| `pages/InicioPage.tsx` | Indicadores del período, cursos con más demanda, pendientes | `catalogoService`, `notaService` |
| `pages/EstudiantePage.tsx` | Lista con búsqueda y formulario «Nuevo estudiante» | `estudianteService`, `expedienteService` |
| `pages/CursoPage.tsx` | Cursos del período, materias y profesores | `catalogoService` |
| `pages/MatriculaPage.tsx` | Selección de cursos con validaciones en vivo | `matriculaService`, `catalogoService` |
| `pages/NotaPage.tsx` | Registro de parciales y proyecto; nota final y estado | `notaService`, `catalogoService` |
| `pages/ExpedientePage.tsx` | Historial, promedio, avance y próximas materias | `expedienteService`, `catalogoService` |

## Dependencias

```text
models/regla ──┬── estudianteService ── EstudiantePage
               ├── notaService ──┬── NotaPage
               │                 ├── InicioPage
               │                 └── matriculaService ──┬── MatriculaPage
               │                                        └── expedienteService ── ExpedientePage, EstudiantePage
data/dato ── catalogoService ── (todas las pantallas)
```

## Procesos

- **Registro de estudiante:** validar nombre, correo, teléfono (8 dígitos), fecha dd/mm/aaaa y edad mínima (16) → crear con estado Activo.
- **Matrícula:** estudiante activo → elegir cursos → bloquear los ya aprobados, sin requisito o sin cupo → validar créditos (máximo 18), choque de horario y un grupo por materia → confirmar.
- **Notas:** registrar parcial 1, parcial 2 y proyecto (0 a 100) → nota final ponderada (30 %, 30 %, 40 %) redondeada → estado (70 aprueba, 60 a 69 ampliación) → publicar cuando todas estén completas.
- **Expediente:** el estado de la nota define las materias aprobadas, que a su vez habilitan los requisitos de la matrícula y el avance de la carrera.

Un cambio en la regla de la nota (pesos o notas mínimas) afecta notas, matrícula (requisitos aprobados), expediente (promedio y avance) e inicio.
