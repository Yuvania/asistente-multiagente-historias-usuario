"""Almacenamiento de los documentos de la HU: Azure Blob Storage (ver ``almacenamiento_azure_service.py``).

Se configura con las variables ``AZURE_STORAGE_*``. Sin ellas, la pantalla de documentos explica qué falta.
El navegador nunca habla con el almacenamiento: todo pasa por el backend, que valida la sesión y la acción.
"""
from __future__ import annotations

import logging
from typing import Protocol

logger = logging.getLogger(__name__)


class AlmacenamientoError(RuntimeError):
    """El almacenamiento no respondió o rechazó la operación. El mensaje no incluye datos sensibles."""


class AlmacenamientoNoEncontradoError(AlmacenamientoError):
    """El archivo no existe en el almacenamiento."""


class Almacenamiento(Protocol):
    """Lo que necesitan los documentos de la HU de un almacenamiento de archivos."""

    def guardar(self, clave: str, contenido: bytes, tipo_contenido: str) -> None: ...
    def leer(self, clave: str) -> bytes: ...
    def borrar(self, clave: str) -> None: ...


def almacenamiento_desde_entorno() -> Almacenamiento | None:
    """Azure Blob Storage; None si le faltan variables (la pantalla explica que falta configurarlo)."""
    from agentes.documentos.almacenamiento_azure_service import (
        AlmacenamientoAzureBlobService,
        configuracion_blob_desde_entorno,
    )

    configuracion = configuracion_blob_desde_entorno()
    if configuracion is None:
        logger.info("almacenamiento_no_configurado", extra={"event": "almacenamiento_no_configurado"})
        return None
    return AlmacenamientoAzureBlobService(configuracion)
