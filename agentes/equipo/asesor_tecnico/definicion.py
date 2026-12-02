"""Agente Asesor Técnico: encuentra todos los lugares del sistema que afecta un cambio."""
from agentes.equipo.contrato import DefinicionAgente, PropiedadAgente

DEFINICION = DefinicionAgente(
    id="asesor_tecnico",
    constante="TECHNICAL_ADVISOR",
    nombre="Asesor Técnico",
    orden=20,
    descripcion="Análisis técnico basado en evidencia recuperada de fuentes permitidas.",
    propiedad=PropiedadAgente(
        autonomia="Decide qué buscar en el repositorio de código y qué archivos abrir (hasta tres rondas).",
        razonamiento="Identifica módulos, dependencias y riesgos, y los explica en lenguaje de negocio.",
        herramienta="Código del repositorio del sistema de la HU, sus reglas y HU similares; estándares de la organización.",
        memoria="Contexto de la HU consultada y Repositorio de HU.",
    ),
    herramienta={
        "consultar_estandares", "consultar_codigo_demo", "buscar_referencias_codigo",
        "leer_archivo_codigo", "buscar_hu_similares", "consultar_reglas_sistema",
    },
    fuente={
        "estandares": {"simulated_fixture"},
        "codigo": {"system_code"},
        "hu_aprobadas": {"approved_history"},
        "reglas": {"system_source"},
    },
    maximo_ronda=3,
    # Herramientas propias del Asesor (código de solo lectura), además de las de conocimiento.
    herramienta_extra="agentes.analista.mcp.technical_tools:registrar_herramienta_codigo",
    nivel_modelo="liviano",
)
