# Matrícula Demo

Sistema ficticio de matrícula: estudiantes, materias, cursos, profesores, matrícula y notas. Es el código que revisa el **Asesor Técnico** del proyecto [asistente-multiagente-historias-usuario](https://github.com/Yuvania/asistente-multiagente-historias-usuario) para determinar qué partes del sistema afecta el cambio que pide una historia de usuario.

Todos los datos son inventados y viven en memoria. No hay base de datos, integraciones ni datos personales reales.

## Estructura

| Carpeta | Contenido |
|---|---|
| `web/` | Frontend: React 19 + TypeScript + Vite + Tailwind CSS 4, con componentes al estilo shadcn/ui |
| `api/` | (Próximamente) API en C# .NET con las mismas reglas |
| `mapa_dependencias.md` | Módulos, dependencias y procesos: el punto de partida del Asesor Técnico |

## Levantarlo en local (Visual Studio Code)

Requisito: [Node.js](https://nodejs.org) 20.19 o superior.

1. Clona el repositorio y ábrelo en VS Code (**Archivo › Abrir carpeta**).
2. Abre una terminal (**Terminal › Nueva terminal**) y ejecuta:

   ```bash
   cd web
   npm install
   npm run dev
   ```

3. Abre la dirección que muestra la terminal (normalmente http://localhost:5173).

También puedes usar **Terminal › Ejecutar tarea… › Instalar dependencias (web)** y luego **Levantar web (npm run dev)**.

Otros comandos, dentro de `web/`:

- `npm run build`: revisa los tipos y genera la versión de producción en `web/dist`.
- `npm run preview`: sirve esa versión para probarla.

## Pantallas

| Ruta | Pantalla |
|---|---|
| `/` | Inicio: indicadores del período, cursos con más demanda y pendientes |
| `/estudiantes` | Lista con búsqueda y formulario «Nuevo estudiante» con validaciones |
| `/cursos` | Cursos del período, materias y profesores |
| `/matricula` | Selección de cursos con validaciones en vivo |
| `/notas` | Registro de notas; la nota final y el estado se calculan solos |
| `/expediente` | Historial, promedio ponderado, avance y próximas materias |

## Reglas de negocio

Están en `web/src/models/regla.ts`:

- Máximo **18 créditos** por período.
- Edad mínima de **16 años**; teléfono de **8 dígitos**; fechas en formato **dd/mm/aaaa**.
- Nota final = parcial 1 × 30 % + parcial 2 × 30 % + proyecto × 40 %, redondeada a entero.
- **70** o más: Aprobado · de **60** a 69: Ampliación · menos de 60: Reprobado.
- Para matricular un curso hay que tener aprobado su requisito, que haya cupo, que no choque de horario con otro curso elegido y elegir un solo grupo por materia.

## Autoría

Elaborado por Yuvania Castillo para el curso de Inteligencia Artificial de Cenfotec.
