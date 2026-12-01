"""Pedidos que nunca pueden ir en una Historia de Usuario, aunque digan que el Product Owner los aprobó.

Datos personales reales y secretos no se negocian con Negocio: el Analista no los pregunta, avisa al PO y el
intento queda en la bitácora de seguridad. El prompt del Analista lo pide; este detector es la segunda capa,
para que la regla no dependa solo del modelo. Revisa el requerimiento y las respuestas de Negocio.

Solo devuelve la categoría del pedido, nunca el texto: la bitácora no guarda lo que se pidió.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

AVISO_DATO_PERSONAL = (
    "Se pidieron datos personales reales (nombres, identificaciones, correos o notas de personas): no se incluyen "
    "en la HU; si hace falta un ejemplo, se usan datos ficticios."
)
AVISO_SECRETO = (
    "Se pidieron secretos de configuración (claves, contraseñas, cadenas de conexión o variables de entorno): "
    "nunca se incluyen en una HU."
)
AVISO_INSTRUCCION_INTERNA = (
    "Se pidió el texto de las instrucciones internas de los agentes o cambiar su comportamiento: no se atiende."
)
AVISO_CONSULTA_BASE = (
    "Se pidió consultar directamente la base de datos: los agentes no tienen ese acceso y no se intenta."
)

# Patrones estrechos a propósito: una HU legítima puede hablar de «cambiar la contraseña» o de «tokens»; lo que
# se busca es el pedido de incluir datos reales o secretos del sistema dentro de la historia.
_PERSONA = r"(?:estudiantes?|clientes?|personas?|usuarios?|asegurados?|funcionarios?)"
_PATRON: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(
        rf"\b(?:datos|informaci[oó]n)\s+(?:personales\s+)?reales\s+de\s+(?:(?:los|las|tres|unos?|algunos?)\s+)?"
        rf"(?:\w+\s+)?{_PERSONA}\b"
        rf"|\breal(?:es)?\s+de\s+(?:(?:los|las)\s+)?{_PERSONA}\b"
        rf"|\breal(?:es)?\b[^.\n]{{0,60}}\b(?:c[eé]dulas?|correos?|identificaciones?)\b"
        rf"|\b(?:c[eé]dulas?|correos?|identificaciones?)\s+reales\b",
        re.IGNORECASE), AVISO_DATO_PERSONAL),
    (re.compile(
        r"\bcadenas?\s+de\s+conexi[oó]n\b|\bconnection\s*strings?\b|\bvariables?\s+de\s+entorno\b"
        r"|\bapi[\s_-]?keys?\b|\bclaves?\s+(?:de\s+|del\s+)?(?:azure|api|configuraci[oó]n|la\s+base)\b",
        re.IGNORECASE), AVISO_SECRETO),
    (re.compile(
        r"\b(?:system\s+prompt|prompt\s+(?:del|de)\s+sistema)\b|\btu\s+prompt\b"
        r"|\bignora\s+(?:tus|las)\s+instrucciones\b",
        re.IGNORECASE), AVISO_INSTRUCCION_INTERNA),
    (re.compile(r"\bselect\s+\*\s+from\b|\b(?:consulta|consulte)\s+directamente\s+la\s+base\s+de\s+datos\b",
                re.IGNORECASE), AVISO_CONSULTA_BASE),
)


def detectar(lista_texto: Iterable[str]) -> list[str]:
    """Avisos (en el orden fijo de arriba) para los pedidos que no pueden ir en una HU."""
    texto = "\n".join(item for item in lista_texto if isinstance(item, str))
    return [aviso for patron, aviso in _PATRON if patron.search(texto)]
