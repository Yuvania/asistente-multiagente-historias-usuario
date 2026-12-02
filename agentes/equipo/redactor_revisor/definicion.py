"""Agente Redactor-Revisor: redacta la HU con lo aclarado y la revisa antes del Product Owner."""
from agentes.equipo.contrato import DefinicionAgente, PropiedadAgente

DEFINICION = DefinicionAgente(
    id="redactor_revisor",
    constante="WRITER_REVIEWER",
    nombre="Redactor-Revisor",
    orden=30,
    descripcion="Redacción y revisión acotada de historias de usuario; nunca aprueba.",
    propiedad=PropiedadAgente(
        autonomia="Decide qué estándares y HU similares consultar y si la historia requiere corrección.",
        razonamiento="Evalúa la historia contra los estándares y el checklist de calidad.",
        herramienta="Reglas y HU similares del sistema de la HU; estándares y checklist de la organización.",
        memoria="Análisis aclarado, historia anterior, observaciones de la ronda previa y Repositorio de HU.",
    ),
    herramienta={"consultar_estandares", "aplicar_checklist_vacios", "buscar_hu_similares", "consultar_reglas_sistema"},
    fuente={
        "estandares": {"simulated_fixture"},
        "checklist": {"simulated_fixture"},
        "hu_aprobadas": {"approved_history"},
        "reglas": {"system_source"},
    },
    maximo_ronda=1,
    # Escribe la historia que se aprueba: se le exige más.
    umbral_confianza=0.9,
)
