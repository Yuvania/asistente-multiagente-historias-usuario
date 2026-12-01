# Fuentes del conocimiento

Archivos JSON que consultan las herramientas MCP. Describen el sistema ficticio **Matrícula Demo**, el mismo cuyo código revisa el Asesor Técnico ([sistema-matricula-demo](https://github.com/Yuvania/sistema-matricula-demo), con copia de respaldo en `ejemplos/matricula_demo`). Todo el contenido es ficticio.

| Archivo | Herramienta | Campos |
|---|---|---|
| `glosario.json` | `consultar_glosario` | `termino`, `definicion`, `fuente` (dice en qué archivo vive el término), `terminos` |
| `estandares.json` | `consultar_estandares` | `id`, `titulo`, `regla`, `referencia`, `terminos` |
| `checklist_vacios.json` | `aplicar_checklist_vacios` | `id` (GUID), `categoria`, `descripcion`, `terminos` |
| `hu_similares.json` | `buscar_hu_similares` | `id`, `titulo`, `resumen`, `aclaraciones`, `terminos` |

## Tipos de estándar

| Prefijo | Qué es | Marca al inicio de la regla |
|---|---|---|
| `FORM-`, `BOTO-`, `TABL-`, `MENS-`, `ADJU-`, `IDEN-`, `A11Y-`, `STD-REF-` | Estándares de interfaz de la organización | — |
| `CODI-` | Estándares de código del equipo | — |
| `MODU-` | Mapa de módulos del sistema; `referencia` es el archivo principal | `[CONTEXTO del sistema Matrícula Demo]` |
| `RN-` | Regla vigente, implementada en el código; `referencia` es `archivo · símbolo` | `[REGLA vigente del sistema]` |
| `SIM-` | Regla que **no** existe en el código y hay que confirmar con Negocio | `[SIMULADO, confirmar con Negocio]` |

- `terminos` son las palabras clave con las que se encuentra la entrada.
- Los ID deben ser únicos.
- `hu_similares.json` son HU históricas que explican por qué el código es como es.
- La prueba `agentes/analista/tests/unit/test_coherencia_fuente.py` comprueba que cada regla `RN-` y cada término del glosario apunten a un archivo y símbolo que existen, y que los valores citados (por ejemplo `MAXIMO_CREDITO_PERIODO = 18`) coincidan con `web/src/models/regla.ts`. Si cambias el código, actualiza las fuentes.
- Al editar un archivo hay que reiniciar FastAPI (el MCP lee los archivos al arrancar).
