"""Almacenamiento de documentos en Azure Blob Storage (API REST con clave compartida, sin SDK adicional).

Variables de entorno (se usan cuando ``ALMACENAMIENTO_PROVEEDOR=azure``):

- ``AZURE_STORAGE_ACCOUNT``: nombre de la cuenta de almacenamiento.
- ``AZURE_STORAGE_KEY``: una de sus dos claves de acceso (key1 o key2).
- ``AZURE_STORAGE_CONTAINER``: contenedor privado (``documentos-hu`` por defecto). Si no existe, se crea privado al
  guardar el primer archivo.

El navegador nunca habla con Azure: todo pasa por el backend, que valida la sesión y la acción. Con el versionado de
blobs y la eliminación temporal activados en la cuenta, un archivo eliminado queda recuperable, igual que en B2.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import logging
import os
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import format_datetime
from urllib.parse import quote

import httpx

from agentes.documentos.almacenamiento_service import AlmacenamientoError, AlmacenamientoNoEncontradoError

logger = logging.getLogger(__name__)

VERSION_API_BLOB = "2023-11-03"
CONTENEDOR_POR_DEFECTO = "documentos-hu"
_PATRON_CUENTA = re.compile(r"^[a-z0-9]{3,24}$")
_PATRON_CONTENEDOR = re.compile(r"^[a-z0-9](?:[a-z0-9]|-(?=[a-z0-9])){2,62}$")


@dataclass(frozen=True)
class ConfiguracionBlob:
    cuenta: str
    contenedor: str
    clave: str = field(repr=False)

    @property
    def endpoint(self) -> str:
        return f"https://{self.cuenta}.blob.core.windows.net"


def configuracion_blob_desde_entorno() -> ConfiguracionBlob | None:
    """None si falta la cuenta o la clave, o si no son válidas: la pantalla explica que falta configurarlo."""
    cuenta = (os.environ.get("AZURE_STORAGE_ACCOUNT") or "").strip().lower()
    clave = (os.environ.get("AZURE_STORAGE_KEY") or "").strip()
    contenedor = (os.environ.get("AZURE_STORAGE_CONTAINER") or CONTENEDOR_POR_DEFECTO).strip().lower()
    if not cuenta or not clave:
        return None
    if not _PATRON_CUENTA.match(cuenta) or not _PATRON_CONTENEDOR.match(contenedor):
        logger.warning("almacenamiento_azure_configuracion_invalida", extra={"event": "almacenamiento_azure_configuracion_invalida"})
        return None
    try:
        base64.b64decode(clave, validate=True)
    except (binascii.Error, ValueError):
        logger.warning("almacenamiento_azure_clave_invalida", extra={"event": "almacenamiento_azure_clave_invalida"})
        return None
    return ConfiguracionBlob(cuenta=cuenta, contenedor=contenedor, clave=clave)


class AlmacenamientoAzureBlobService:
    """Guardar, leer y borrar un blob con firma «SharedKey». Los errores no exponen credenciales."""

    _INTENTOS = 2

    def __init__(self, configuracion: ConfiguracionBlob, *, transporte: httpx.BaseTransport | None = None,
                 reloj=None) -> None:
        self.configuracion = configuracion
        self.bucket = configuracion.contenedor
        self._llave = base64.b64decode(configuracion.clave)
        self._cliente = httpx.Client(base_url=configuracion.endpoint, timeout=httpx.Timeout(60.0, connect=10.0),
                                     transport=transporte)
        self._reloj = reloj or (lambda: datetime.now(UTC))

    # --- Operaciones ---------------------------------------------------------------------------------
    def guardar(self, clave: str, contenido: bytes, tipo_contenido: str) -> None:
        mensaje = "No se pudo guardar el archivo en el almacenamiento. Intente de nuevo."
        extra = {"x-ms-blob-type": "BlockBlob", "x-ms-blob-content-type": tipo_contenido, "Content-Type": tipo_contenido}
        try:
            self._enviar("PUT", self.ruta(clave), contenido, extra, mensaje)
        except AlmacenamientoNoEncontradoError:
            # El contenedor todavía no existe: se crea privado (sin acceso público) y se vuelve a intentar.
            self._crear_contenedor(mensaje)
            self._enviar("PUT", self.ruta(clave), contenido, extra, mensaje)

    def leer(self, clave: str) -> bytes:
        return self._enviar("GET", self.ruta(clave), b"", {}, "No se pudo leer el archivo del almacenamiento. Intente de nuevo.")

    def borrar(self, clave: str) -> None:
        self._enviar("DELETE", self.ruta(clave), b"", {}, "No se pudo eliminar el archivo del almacenamiento. Intente de nuevo.")

    def _crear_contenedor(self, mensaje: str) -> None:
        ruta = "/" + quote(self.bucket, safe="")
        self._enviar("PUT", ruta, b"", {}, mensaje, consulta={"restype": "container"})
        logger.info("almacenamiento_azure_contenedor_creado", extra={"event": "almacenamiento_azure_contenedor_creado"})

    # --- Firma y envío -------------------------------------------------------------------------------
    def ruta(self, clave: str) -> str:
        return "/" + quote(self.bucket, safe="") + "/" + quote(clave, safe="/-_.~")

    def firmar(self, metodo: str, ruta: str, contenido: bytes, encabezado: dict[str, str],
               consulta: dict[str, str] | None = None) -> dict[str, str]:
        """Encabezados firmados con «Shared Key» de Azure Storage (versión 2015-02-21 o posterior)."""
        fecha = format_datetime(self._reloj().astimezone(UTC), usegmt=True)
        firmado = {"x-ms-date": fecha, "x-ms-version": VERSION_API_BLOB}
        todo = {**{nombre.lower(): valor for nombre, valor in encabezado.items()}, **firmado}
        largo = str(len(contenido)) if contenido else ""
        encabezado_ms = "".join(f"{nombre}:{todo[nombre].strip()}\n" for nombre in sorted(todo) if nombre.startswith("x-ms-"))
        recurso = f"/{self.configuracion.cuenta}{ruta}"
        for nombre in sorted(consulta or {}):
            recurso += f"\n{nombre.lower()}:{(consulta or {})[nombre]}"
        texto_a_firmar = "\n".join([
            metodo, "", "", largo, "", todo.get("content-type", ""), "", "", "", "", "", "",
        ]) + "\n" + encabezado_ms + recurso
        firma = base64.b64encode(hmac.new(self._llave, texto_a_firmar.encode("utf-8"), hashlib.sha256).digest()).decode()
        return {**firmado, "Authorization": f"SharedKey {self.configuracion.cuenta}:{firma}"}

    def _enviar(self, metodo: str, ruta: str, contenido: bytes, extra: dict[str, str], mensaje: str,
                consulta: dict[str, str] | None = None) -> bytes:
        ultimo: Exception | None = None
        for _ in range(self._INTENTOS):
            encabezado = {**extra, **self.firmar(metodo, ruta, contenido, extra, consulta)}
            if metodo == "PUT" and not contenido:
                encabezado["Content-Length"] = "0"
            try:
                respuesta = self._cliente.request(metodo, ruta, params=consulta, content=contenido or None, headers=encabezado)
            except httpx.HTTPError as exc:  # red o tiempo agotado: se reintenta una vez
                ultimo = exc
                continue
            if respuesta.status_code < 300 or (metodo == "DELETE" and respuesta.status_code == 404):
                return respuesta.content
            if respuesta.status_code == 409 and consulta == {"restype": "container"}:
                return b""  # el contenedor ya existía (otro proceso lo creó)
            ultimo = AlmacenamientoError(f"HTTP {respuesta.status_code}")
            if respuesta.status_code == 404:
                raise AlmacenamientoNoEncontradoError(mensaje)
            if respuesta.status_code < 500:
                break  # credenciales o permisos: reintentar no cambia nada
        logger.warning("almacenamiento_fallido", extra={"event": "almacenamiento_fallido", "proveedor": "azure",
                                                         "operacion": metodo, "error": str(ultimo)[:80] if ultimo else "desconocido"})
        raise AlmacenamientoError(mensaje)
