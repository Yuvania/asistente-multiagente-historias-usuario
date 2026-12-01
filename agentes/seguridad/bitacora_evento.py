"""Eventos de seguridad que detectan los agentes y el filtro de Azure, para la bitácora de seguridad.

El grafo y el servicio en segundo plano no conocen el repositorio de seguridad: ``main`` lo conecta al arrancar
con ``configurar``. Sin bitácora (pruebas, modo local) el evento solo queda en el log. Anotar nunca detiene el
flujo: si la base falla, se registra el error y el flujo sigue.

Solo se anota que hubo un intento, nunca el texto del requerimiento ni los datos que se pidieron.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

EVENTO_CONTENIDO_BLOQUEADO = "contenido_bloqueado"
EVENTO_DATO_SENSIBLE = "dato_sensible_solicitado"

Anotador = Callable[[dict[str, Any] | None, str, str, str], None]
_anotador: Anotador | None = None


def configurar(anotador: Anotador | None) -> None:
    """Conecta la bitácora (``RepositorioSeguridad.anotar``) o la desconecta con ``None``."""
    global _anotador
    _anotador = anotador


def anotar_evento(evento: str, objetivo: str, detalle: str, autor: dict[str, Any] | None = None) -> bool:
    """Anota el evento. Devuelve False si no hay bitácora o si no se pudo guardar (el flujo sigue igual)."""
    logger.warning("evento_seguridad", extra={"event": "evento_seguridad", "evento": evento})
    if _anotador is None:
        return False
    try:
        _anotador(autor, evento, objetivo, detalle)
        return True
    except Exception as exc:  # la bitácora no debe detener el flujo
        logger.error("evento_seguridad_no_anotado", extra={
            "event": "evento_seguridad_no_anotado", "evento": evento, "error": type(exc).__name__,
        })
        return False
