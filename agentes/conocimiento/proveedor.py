"""Dónde vive el conocimiento: Azure AI Search, con los embeddings de Azure OpenAI.

Antes se elegía entre Pinecone y Azure con ``BUSCADOR_CONOCIMIENTO``; hoy Azure es el único almacén.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

NOMBRE_VISIBLE = "Azure AI Search"


def conocimiento_configurado() -> bool:
    """Hay credenciales de Azure AI Search y de los embeddings (no se conecta a nada)."""
    from .azure_service import ConfiguracionAzure

    return ConfiguracionAzure.desde_entorno().completa


def crear_cliente_conocimiento() -> Any:
    """Cliente de Azure AI Search; no se conecta al construirse."""
    from .azure_service import ConocimientoAzureService

    return ConocimientoAzureService()


def crear_vectorizador() -> Callable[[list[str]], list[list[float]]] | None:
    """Función de embeddings de Azure OpenAI; ``None`` si no hay credenciales."""
    if not conocimiento_configurado():
        return None
    from .azure_service import ConfiguracionAzure, EmbeddingAzureService

    return EmbeddingAzureService(ConfiguracionAzure.desde_entorno()).vectorizar
