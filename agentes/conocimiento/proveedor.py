"""Elige dónde vive el conocimiento: Pinecone (por defecto) o Azure (AI Search + Azure OpenAI).

``BUSCADOR_CONOCIMIENTO=pinecone`` mantiene el comportamiento de siempre. ``BUSCADOR_CONOCIMIENTO=azure`` usa
``ConocimientoAzureService``. Un valor desconocido se registra y se trata como Pinecone, para no dejar al
servicio sin conocimiento por un error de escritura en la variable.
"""
from __future__ import annotations

import logging
import os
from collections.abc import Callable
from typing import Any, Literal

logger = logging.getLogger(__name__)

Proveedor = Literal["pinecone", "azure"]
PROVEEDOR_PERMITIDO: tuple[Proveedor, ...] = ("pinecone", "azure")
NOMBRE_VISIBLE: dict[str, str] = {"pinecone": "Pinecone", "azure": "Azure AI Search"}


def proveedor_conocimiento() -> Proveedor:
    valor = os.environ.get("BUSCADOR_CONOCIMIENTO", "pinecone").strip().casefold() or "pinecone"
    if valor not in PROVEEDOR_PERMITIDO:
        logger.warning("buscador_conocimiento_desconocido", extra={"event": "buscador_conocimiento_desconocido"})
        return "pinecone"
    return valor  # type: ignore[return-value]


def nombre_visible() -> str:
    return NOMBRE_VISIBLE[proveedor_conocimiento()]


def conocimiento_configurado() -> bool:
    """Hay credenciales para el proveedor elegido (no se conecta a nada)."""
    if proveedor_conocimiento() == "azure":
        from .azure_service import ConfiguracionAzure

        return ConfiguracionAzure.desde_entorno().completa
    from .config import PineconeSettings

    return bool(PineconeSettings.from_environment().api_key)


def crear_cliente_conocimiento() -> Any:
    """Cliente del proveedor elegido; ninguno se conecta al construirse."""
    if proveedor_conocimiento() == "azure":
        from .azure_service import ConocimientoAzureService

        return ConocimientoAzureService()
    from .client import PineconeKnowledgeClient

    return PineconeKnowledgeClient()


def crear_vectorizador() -> Callable[[list[str]], list[list[float]]] | None:
    """Función de embeddings del proveedor elegido; ``None`` si no hay credenciales."""
    if not conocimiento_configurado():
        return None
    if proveedor_conocimiento() == "azure":
        from .azure_service import ConfiguracionAzure, EmbeddingAzureService

        return EmbeddingAzureService(ConfiguracionAzure.desde_entorno()).vectorizar
    from .similitud import _vectorizar_con_pinecone

    return _vectorizar_con_pinecone
