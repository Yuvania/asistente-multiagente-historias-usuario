"""Almacenamiento de los documentos de la HU: Backblaze B2 (API S3, por defecto) o Azure Blob Storage.

``ALMACENAMIENTO_PROVEEDOR`` elige el proveedor: ``b2`` (por defecto; sirve igual para Cloudflare R2 o Amazon S3)
o ``azure`` (ver ``almacenamiento_azure_service.py``). Con ``azure``, si B2 sigue configurado, se usa como respaldo
de lectura: un documento subido antes del cambio se lee de B2 y se copia a Azure la primera vez que se descarga.

B2 se configura con cuatro variables de entorno; cambiar de proveedor compatible con S3 es solo cambiar sus valores:

- ``ALMACENAMIENTO_ENDPOINT``: dirección S3 del proveedor, por ejemplo ``https://s3.us-west-004.backblazeb2.com``.
- ``ALMACENAMIENTO_BUCKET``: nombre del bucket (privado).
- ``ALMACENAMIENTO_KEY_ID`` y ``ALMACENAMIENTO_KEY``: la llave de aplicación, limitada a ese bucket.

El navegador nunca habla con el proveedor: todo pasa por el backend, que valida la sesión y la acción.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from urllib.parse import quote, urlsplit

import httpx

logger = logging.getLogger(__name__)

VARIABLE_ALMACENAMIENTO = ("ALMACENAMIENTO_ENDPOINT", "ALMACENAMIENTO_BUCKET", "ALMACENAMIENTO_KEY_ID", "ALMACENAMIENTO_KEY")


class AlmacenamientoError(RuntimeError):
    """El proveedor no respondió o rechazó la operación. El mensaje es seguro para mostrar."""


class AlmacenamientoNoEncontradoError(AlmacenamientoError):
    """El objeto (o el contenedor) no existe en el proveedor."""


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
    """Cliente S3 mínimo (guardar, leer y borrar un objeto) con firma AWS Signature V4 sobre httpx.

    No usa boto3: su dependencia ``python-dateutil`` choca con la que exige Pinecone. Las tres operaciones son
    peticiones HTTP firmadas; los errores se traducen sin exponer credenciales.
    """

    _INTENTOS = 2

    def __init__(self, configuracion: ConfiguracionAlmacenamiento, *, transporte: httpx.BaseTransport | None = None,
                 reloj=None) -> None:
        self.configuracion = configuracion
        self.bucket = configuracion.bucket
        self._host = urlsplit(configuracion.endpoint).netloc
        self._cliente = httpx.Client(base_url=configuracion.endpoint, timeout=httpx.Timeout(60.0, connect=10.0),
                                     transport=transporte)
        self._reloj = reloj or (lambda: datetime.now(UTC))

    # --- Operaciones ---------------------------------------------------------------------------------
    def guardar(self, clave: str, contenido: bytes, tipo_contenido: str) -> None:
        self._enviar("PUT", clave, contenido, {"Content-Type": tipo_contenido},
                     "No se pudo guardar el archivo en el almacenamiento. Intente de nuevo.")

    def leer(self, clave: str) -> bytes:
        return self._enviar("GET", clave, b"", {}, "No se pudo leer el archivo del almacenamiento. Intente de nuevo.")

    def borrar(self, clave: str) -> None:
        self._enviar("DELETE", clave, b"", {}, "No se pudo eliminar el archivo del almacenamiento. Intente de nuevo.")

    # --- Firma y envío -------------------------------------------------------------------------------
    def ruta(self, clave: str) -> str:
        """Estilo de ruta: /bucket/clave, con cada segmento codificado una sola vez."""
        return "/" + quote(self.bucket, safe="") + "/" + quote(clave, safe="/-_.~")

    def firmar(self, metodo: str, ruta: str, contenido: bytes) -> dict[str, str]:
        ahora = self._reloj()
        fecha_hora = ahora.strftime("%Y%m%dT%H%M%SZ")
        fecha = ahora.strftime("%Y%m%d")
        huella = hashlib.sha256(contenido).hexdigest()
        encabezado_firmado = "host;x-amz-content-sha256;x-amz-date"
        solicitud_canonica = "\n".join([
            metodo, ruta, "",
            f"host:{self._host}\nx-amz-content-sha256:{huella}\nx-amz-date:{fecha_hora}\n",
            encabezado_firmado, huella,
        ])
        alcance = f"{fecha}/{self.configuracion.region}/s3/aws4_request"
        texto_a_firmar = "\n".join([
            "AWS4-HMAC-SHA256", fecha_hora, alcance, hashlib.sha256(solicitud_canonica.encode()).hexdigest(),
        ])
        llave = ("AWS4" + self.configuracion.key).encode()
        for parte in (fecha, self.configuracion.region, "s3", "aws4_request"):
            llave = hmac.new(llave, parte.encode(), hashlib.sha256).digest()
        firma = hmac.new(llave, texto_a_firmar.encode(), hashlib.sha256).hexdigest()
        return {
            "x-amz-date": fecha_hora,
            "x-amz-content-sha256": huella,
            "Authorization": (f"AWS4-HMAC-SHA256 Credential={self.configuracion.key_id}/{alcance}, "
                              f"SignedHeaders={encabezado_firmado}, Signature={firma}"),
        }

    def _enviar(self, metodo: str, clave: str, contenido: bytes, extra: dict[str, str], mensaje: str) -> bytes:
        ruta = self.ruta(clave)
        ultimo: Exception | None = None
        for _ in range(self._INTENTOS):
            try:
                respuesta = self._cliente.request(metodo, ruta, content=contenido or None,
                                                  headers={**self.firmar(metodo, ruta, contenido), **extra})
            except httpx.HTTPError as exc:  # red o tiempo agotado: se reintenta una vez
                ultimo = exc
                continue
            if respuesta.status_code < 300 or (metodo == "DELETE" and respuesta.status_code == 404):
                return respuesta.content
            ultimo = AlmacenamientoError(f"HTTP {respuesta.status_code}")
            if metodo == "GET" and respuesta.status_code == 404:
                raise AlmacenamientoNoEncontradoError(mensaje)
            if respuesta.status_code < 500:
                break  # credenciales, permisos o clave inexistente: reintentar no cambia nada
        logger.warning("almacenamiento_fallido", extra={"event": "almacenamiento_fallido", "operacion": metodo,
                                                         "error": str(ultimo)[:80] if ultimo else "desconocido"})
        raise AlmacenamientoError(mensaje)


class AlmacenamientoConRespaldoService:
    """Guarda en el proveedor principal; lee del respaldo lo que todavía no se copió y lo copia al principal."""

    def __init__(self, principal: Almacenamiento, respaldo: Almacenamiento) -> None:
        self.principal = principal
        self.respaldo = respaldo
        self.bucket = getattr(principal, "bucket", "")

    def guardar(self, clave: str, contenido: bytes, tipo_contenido: str) -> None:
        self.principal.guardar(clave, contenido, tipo_contenido)

    def leer(self, clave: str) -> bytes:
        try:
            return self.principal.leer(clave)
        except AlmacenamientoNoEncontradoError:
            contenido = self.respaldo.leer(clave)
        try:
            self.principal.guardar(clave, contenido, "application/octet-stream")
            logger.info("almacenamiento_copiado_desde_respaldo", extra={"event": "almacenamiento_copiado_desde_respaldo"})
        except AlmacenamientoError:
            logger.warning("almacenamiento_copia_fallida", extra={"event": "almacenamiento_copia_fallida"})
        return contenido

    def borrar(self, clave: str) -> None:
        self.principal.borrar(clave)
        try:
            self.respaldo.borrar(clave)
        except AlmacenamientoError:
            logger.warning("almacenamiento_respaldo_no_borrado", extra={"event": "almacenamiento_respaldo_no_borrado"})


def proveedor_almacenamiento() -> str:
    valor = (os.environ.get("ALMACENAMIENTO_PROVEEDOR") or "b2").strip().casefold()
    if valor not in {"b2", "azure"}:
        logger.warning("almacenamiento_proveedor_desconocido", extra={"event": "almacenamiento_proveedor_desconocido"})
        return "b2"
    return valor


def almacenamiento_desde_entorno() -> Almacenamiento | None:
    """El proveedor elegido; None si le faltan variables (la pantalla explica que falta configurarlo)."""
    configuracion = configuracion_desde_entorno()
    b2 = AlmacenamientoS3Service(configuracion) if configuracion is not None else None
    if proveedor_almacenamiento() == "azure":
        from agentes.documentos.almacenamiento_azure_service import (
            AlmacenamientoAzureBlobService,
            configuracion_blob_desde_entorno,
        )

        configuracion_blob = configuracion_blob_desde_entorno()
        if configuracion_blob is None:
            logger.info("almacenamiento_no_configurado", extra={"event": "almacenamiento_no_configurado", "proveedor": "azure"})
            return None
        azure = AlmacenamientoAzureBlobService(configuracion_blob)
        return AlmacenamientoConRespaldoService(azure, b2) if b2 is not None else azure
    if b2 is None:
        logger.info("almacenamiento_no_configurado", extra={"event": "almacenamiento_no_configurado"})
    return b2
