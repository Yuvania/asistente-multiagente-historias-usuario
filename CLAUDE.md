# Instrucciones para Claude Code

Asistente multiagente de historias de usuario (React/Vite + FastAPI + LangGraph + MCP). Antes de cambiar código, lee la skill `estructura-proyecto`; antes de tocar la interfaz, `marca-diseno`.

## Idioma y forma de trabajo
- Responde en español, con listas cortas y en lenguaje claro.
- En cambios grandes, plantea primero el plan y espera la aprobación de Yuvania.
- Si Yuvania interrumpe con otra instrucción, detén lo que estabas haciendo y sigue la nueva.

## Git
- Rama de producción: `main-azure` (Render despliega cada push). Se sube directo a esa rama hasta nuevo aviso.
- Autora de los commits: `Yuvania Castillo <48867897+Yuvania@users.noreply.github.com>`.
- **Nunca agregues líneas de coautoría ni de atribución** (`Co-Authored-By`, «Generated with Claude Code», enlaces de sesión) en commits ni en pull requests. `.claude/settings.json` ya las desactiva.
- Antes de subir: `python -m pytest -q agentes` (con el entorno virtual activo), `npx vitest run` y `npx vite build` en verde.

## Seguridad y privacidad
- Nunca escribas claves, tokens ni contraseñas en el código, en la documentación ni en los mensajes. Van solo en Render, en los secretos de GitHub o en Key Vault.
- No uses nombres de empresas, bancos ni sistemas reales en el repositorio: se dice «plataforma de referencia».
- No subas datos personales.

## Estándares de código
- Nombres en español y en singular (`listaHistoria`, no `historias`).
- Ningún `except`/`catch` vacío o solo con comentario: como mínimo, registra un log.
- Las clases de servicio terminan en `Service` (clase y archivo).
- Colores solo con las variables del tema (`src/styles/_theme.scss`).
- Confirmaciones con `useConfirmacion()`, nunca `window.confirm`, `alert` ni `prompt`.
- Cada cambio de un prompt sube su `**Versión editorial:**`.
- El menú tiene como máximo 2 niveles.
- La Ayuda se escribe para que se lea poco y se entienda; lo de uso diario va al manual (`docs/manual-usuario-borrador.md`).
