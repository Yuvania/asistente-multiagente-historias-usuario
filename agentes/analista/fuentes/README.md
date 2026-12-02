# Fuentes comunes de la organización

Archivos JSON con lo que vale para **todos** los sistemas. Los consultan las herramientas MCP por el recuperador RAG (Azure AI Search, o la copia local si no responde). Todo el contenido es ficticio.

| Archivo | Herramienta | Campos |
|---|---|---|
| `estandares.json` | `consultar_estandares` | `id`, `titulo`, `regla`, `referencia`, `terminos` |
| `checklist_vacios.json` | `aplicar_checklist_vacios` | `id` (GUID), `categoria`, `descripcion`, `terminos` |

## Tipos de estándar

| Prefijo | Qué es |
|---|---|
| `FORM-`, `BOTO-`, `TABL-`, `MENS-`, `ADJU-`, `IDEN-`, `A11Y-`, `STD-REF-` | Estándares de interfaz de la organización |
| `CODI-` | Estándares de código del equipo |

- `terminos` son las palabras clave con las que se encuentra la entrada.
- Los ID deben ser únicos.
- Al editar un archivo, la carga automática lo vuelve a subir a Azure AI Search (compara la huella del archivo).

## Lo que no va aquí

Nada que sea de un sistema en particular. El glosario, las reglas, las HU aprobadas y el código de cada sistema salen de la base de datos y del repositorio registrado en **Mantenimiento › Sistemas**:

| Qué | De dónde sale | Herramienta |
|---|---|---|
| Glosario y reglas | Se generan del código del sistema; la persona puede editar, eliminar o agregar | `consultar_glosario`, `consultar_reglas_sistema` |
| HU similares | HU aprobadas por el Product Owner en ese mismo sistema | `buscar_hu_similares` |
| Código | Copia de solo lectura del repositorio del sistema (`repositorio_sistema/<id>`), al día automáticamente | `buscar_referencias_codigo`, `consultar_codigo_demo`, `leer_archivo_codigo` |

El backend filtra todo por el sistema de la HU (el agente no lo elige). Ver `agentes/sistemas/`.
