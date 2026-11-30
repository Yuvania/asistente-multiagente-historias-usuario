"""Elige el motor con el que los agentes hablan con el modelo.

``MOTOR_MODELO=opencode`` (por defecto): OpenCode Server como intermediario (por ejemplo, OpenCode Go con GLM).
``MOTOR_MODELO=azure``: conexión directa a Azure OpenAI (``AzureOpenAIService``), sin OpenCode.

Los dos tienen la misma interfaz, así que los agentes no cambian. Un valor desconocido se registra y se usa OpenCode.
"""
from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

MOTOR_PERMITIDO = ("opencode", "azure")


def motor_modelo() -> str:
    valor = (os.environ.get("MOTOR_MODELO") or "opencode").strip().casefold() or "opencode"
    if valor not in MOTOR_PERMITIDO:
        logger.warning("motor_modelo_desconocido", extra={"event": "motor_modelo_desconocido"})
        return "opencode"
    return valor


def cliente_modelo(predeterminado: Any) -> Any:
    """La clase de cliente a usar: ``AzureOpenAIService`` con el motor azure; si no, ``predeterminado``.

    Quien llama pasa su propia referencia a ``OpenCodeClient`` para que las pruebas puedan reemplazarla en su módulo.
    """
    if motor_modelo() == "azure":
        from agentes.analista.core.azure_openai_service import AzureOpenAIService

        return AzureOpenAIService
    return predeterminado


def es_motor_azure(cliente: Any) -> bool:
    return getattr(cliente, "motor", None) == "azure"
