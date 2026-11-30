"""Almacenamiento de archivos compatible con S3 (hoy, Backblaze B2; sirve igual Cloudflare R2 o Amazon S3).

Se configura con cuatro variables de entorno; cambiar de proveedor es solo cambiar sus valores:

- ``ALMACENAMIENTO_ENDPOINT``: dirección S3 del proveedor, por ejemplo ``https://s3.us-west-004.backblazeb2.com``.
- ``ALMACENAMIENTO_BUCKET``: nombre del bucket (privado).
- ``ALMACENAMIENTO_KEY_ID`` y ``ALMACENAMIENTO_KEY``: la llave de aplicación, limitada a ese bucket.

El navegador nunca habla con el proveedor: todo pasa por el backend, que valida la sesión y la acción.
"""
from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from typing import Protocol

logger = logging.getLogger(__name__)

VARIABLE_ALMACENAMIENTO = ("ALMACENAMIENTO_ENDPOINT", "ALMACENAMIENTO_BUCKET", "ALMACENAMIENTO_KEY_ID", "ALMACENAMIENTO_KEY")


class AlmacenamientoError(RuntimeError):
    """El proveedor no respondió o rechazó la operación. El mensaje es seguro para mostrar."""


class Almacenamiento(Protocol):
    """Lo que necesitan los documentos de un almacenamiento: guardar, leer y borrar un objeto."""

    def guardar(self, clave: str, contenido: bytes, tipo_contenido: str) -> None: ...
    def leer(self, clave: str) -> bytes: ...
    def borrar(self, clave: str) -> None: ...


@dataclass(frozen=True)
class ConfiguracionAlmacenamiento:
    endpoint: str
    bucket: str
    key_id: str
    key: str

    @property
    def region(self) -> str:
        """La región va en la dirección (s3.<region>.backblazeb2.com); si no se reconoce, «auto» (R2)."""
        coincidencia = re.search(r"s3\.([a-z0-9-]+)\.", self.endpoint)
        return coincidencia.group(1) if coincidencia else "auto"


def configuracion_desde_entorno() -> ConfiguracionAlmacenamiento | None:
    """None si falta alguna variable: la aplicación funciona y la pantalla explica qué falta."""
    valor = {nombre: (os.environ.get(nombre) or "").strip() for nombre in VARIABLE_ALMACENAMIENTO}
    if not all(valor.values()):
        return None
    endpoint = valor["ALMACENAMIENTO_ENDPOINT"]
    if not endpoint.startswith("https://"):
        endpoint = f"https://{endpoint}"
    return ConfiguracionAlmacenamiento(
        endpoint=endpoint, bucket=valor["ALMACENAMIENTO_BUCKET"],
        key_id=valor["ALMACENAMIENTO_KEY_ID"], key=valor["ALMACENAMIENTO_KEY"],
    )


class AlmacenamientoS3Service:
    """Cliente S3 (boto3). Cada operación es una llamada; los errores se traducen sin exponer credenciales."""

    def __init__(self, configuracion: ConfiguracionAlmacenamiento) -> None:
        import boto3
        from botocore.config import Config

        self.bucket = configuracion.bucket
        self._cliente = boto3.client(
            "s3",
            endpoint_url=configuracion.endpoint,
            region_name=configuracion.region,
            aws_access_key_id=configuracion.key_id,
            aws_secret_access_key=configuracion.key,
            # Solo las sumas de verificación que exige S3: algunos proveedores compatibles no aceptan las nuevas.
            config=Config(
                signature_version="s3v4", retries={"max_attempts": 3, "mode": "standard"},
                connect_timeout=10, read_timeout=60,
                request_checksum_calculation="when_required", response_checksum_validation="when_required",
            ),
        )

    def guardar(self, clave: str, contenido: bytes, tipo_contenido: str) -> None:
        try:
            self._cliente.put_object(Bucket=self.bucket, Key=clave, Body=contenido, ContentType=tipo_contenido)
        except Exception as exc:  # boto3 lanza varias familias de errores; se registra el tipo y se avisa sin detalles.
            logger.warning("almacenamiento_guardar_fallido", extra={"event": "almacenamiento_guardar_fallido",
                                                                     "error": type(exc).__name__})
            raise AlmacenamientoError("No se pudo guardar el archivo en el almacenamiento. Intente de nuevo.") from exc

    def leer(self, clave: str) -> bytes:
        try:
            respuesta = self._cliente.get_object(Bucket=self.bucket, Key=clave)
            return respuesta["Body"].read()
        except Exception as exc:
            logger.warning("almacenamiento_leer_fallido", extra={"event": "almacenamiento_leer_fallido",
                                                                  "error": type(exc).__name__})
            raise AlmacenamientoError("No se pudo leer el archivo del almacenamiento. Intente de nuevo.") from exc

    def borrar(self, clave: str) -> None:
        try:
            self._cliente.delete_object(Bucket=self.bucket, Key=clave)
        except Exception as exc:
            logger.warning("almacenamiento_borrar_fallido", extra={"event": "almacenamiento_borrar_fallido",
                                                                    "error": type(exc).__name__})
            raise AlmacenamientoError("No se pudo eliminar el archivo del almacenamiento. Intente de nuevo.") from exc


def almacenamiento_desde_entorno() -> AlmacenamientoS3Service | None:
    configuracion = configuracion_desde_entorno()
    if configuracion is None:
        logger.info("almacenamiento_no_configurado", extra={"event": "almacenamiento_no_configurado"})
        return None
    return AlmacenamientoS3Service(configuracion)
