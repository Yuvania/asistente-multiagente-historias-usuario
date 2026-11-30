"""Almacenamiento de archivos compatible con S3 (hoy, Backblaze B2; sirve igual Cloudflare R2 o Amazon S3).

Se configura con cuatro variables de entorno; cambiar de proveedor es solo cambiar sus valores:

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
            if respuesta.status_code < 500:
                break  # credenciales, permisos o clave inexistente: reintentar no cambia nada
        logger.warning("almacenamiento_fallido", extra={"event": "almacenamiento_fallido", "operacion": metodo,
                                                         "error": str(ultimo)[:80] if ultimo else "desconocido"})
        raise AlmacenamientoError(mensaje)


def almacenamiento_desde_entorno() -> AlmacenamientoS3Service | None:
    configuracion = configuracion_desde_entorno()
    if configuracion is None:
        logger.info("almacenamiento_no_configurado", extra={"event": "almacenamiento_no_configurado"})
        return None
    return AlmacenamientoS3Service(configuracion)
