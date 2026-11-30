"""Documentos en Azure Blob Storage con un servidor falso: firma, contenedor, respaldo en B2 y selección del proveedor."""
from __future__ import annotations

import base64
from datetime import UTC, datetime

import httpx
import pytest

from agentes.documentos.almacenamiento_azure_service import (
    AlmacenamientoAzureBlobService,
    ConfiguracionBlob,
    configuracion_blob_desde_entorno,
)
from agentes.documentos.almacenamiento_service import (
    AlmacenamientoConRespaldoService,
    AlmacenamientoError,
    AlmacenamientoNoEncontradoError,
    AlmacenamientoS3Service,
    almacenamiento_desde_entorno,
)

CLAVE = base64.b64encode(b"llave-secreta-de-prueba-1234567890").decode()
RELOJ = lambda: datetime(2026, 11, 30, 18, 0, 0, tzinfo=UTC)  # noqa: E731
TIPO_PDF = {"x-ms-blob-type": "BlockBlob", "x-ms-blob-content-type": "application/pdf", "Content-Type": "application/pdf"}


def _configuracion() -> ConfiguracionBlob:
    return ConfiguracionBlob(cuenta="historiasdoc", contenedor="documentos-hu", clave=CLAVE)


class BlobFalso:
    def __init__(self, *, contenedor_existe: bool = True) -> None:
        self.contenedor_existe = contenedor_existe
        self.blob: dict[str, bytes] = {}
        self.solicitud: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.solicitud.append(request)
        assert request.headers["Authorization"].startswith("SharedKey historiasdoc:")
        assert request.headers["x-ms-version"] and request.headers["x-ms-date"]
        ruta = request.url.path
        if request.url.params.get("restype") == "container":
            if self.contenedor_existe:
                return httpx.Response(409)
            self.contenedor_existe = True
            return httpx.Response(201)
        if not self.contenedor_existe:
            return httpx.Response(404)
        if request.method == "PUT":
            assert request.headers["x-ms-blob-type"] == "BlockBlob"
            self.blob[ruta] = request.content
            return httpx.Response(201)
        if request.method == "GET":
            return httpx.Response(200, content=self.blob[ruta]) if ruta in self.blob else httpx.Response(404)
        if request.method == "DELETE":
            return httpx.Response(202) if self.blob.pop(ruta, None) is not None else httpx.Response(404)
        return httpx.Response(500)


def _servicio(falso) -> AlmacenamientoAzureBlobService:
    return AlmacenamientoAzureBlobService(_configuracion(), transporte=httpx.MockTransport(falso), reloj=RELOJ)


def test_la_firma_coincide_con_la_del_sdk_oficial():
    # Valor calculado una vez con SharedKeyCredentialPolicy de azure-storage-blob 12.31.1 (misma clave, fecha y solicitud).
    servicio = _servicio(BlobFalso())
    firma = servicio.firmar("PUT", servicio.ruta("hu/abc/doc.pdf"), b"%PDF-1.4 hola", TIPO_PDF)
    assert firma["Authorization"] == "SharedKey historiasdoc:d2UwmxtEJBJJT8KUV+hzUiIT9OU5eD6lt3CrMmxHsUs="
    assert firma["x-ms-date"] == "Mon, 30 Nov 2026 18:00:00 GMT"


def test_guarda_lee_y_borra_un_documento():
    falso = BlobFalso()
    servicio = _servicio(falso)
    servicio.guardar("historias/hu-1/firmada.pdf", b"%PDF-1.4 contenido", "application/pdf")
    assert servicio.leer("historias/hu-1/firmada.pdf") == b"%PDF-1.4 contenido"
    assert falso.solicitud[0].headers["x-ms-blob-content-type"] == "application/pdf"
    servicio.borrar("historias/hu-1/firmada.pdf")
    with pytest.raises(AlmacenamientoNoEncontradoError):
        servicio.leer("historias/hu-1/firmada.pdf")
    servicio.borrar("historias/hu-1/firmada.pdf")  # borrar algo que ya no existe no es un error


def test_crea_el_contenedor_privado_la_primera_vez():
    falso = BlobFalso(contenedor_existe=False)
    servicio = _servicio(falso)
    servicio.guardar("historias/hu-1/a.pdf", b"%PDF", "application/pdf")
    creacion = [request for request in falso.solicitud if request.url.params.get("restype") == "container"]
    assert len(creacion) == 1 and "x-ms-blob-public-access" not in creacion[0].headers
    assert falso.blob["/documentos-hu/historias/hu-1/a.pdf"] == b"%PDF"


def test_el_error_no_expone_detalles_del_proveedor():
    transporte = httpx.MockTransport(lambda _request: httpx.Response(403, text="AuthenticationFailed: secreto"))
    servicio = AlmacenamientoAzureBlobService(_configuracion(), transporte=transporte, reloj=RELOJ)
    with pytest.raises(AlmacenamientoError) as error:
        servicio.guardar("historias/hu-1/a.pdf", b"%PDF", "application/pdf")
    assert "secreto" not in str(error.value)
    assert not isinstance(error.value, AlmacenamientoNoEncontradoError)


class MemoriaAlmacen:
    def __init__(self, inicial: dict[str, bytes] | None = None) -> None:
        self.objeto = dict(inicial or {})

    def guardar(self, clave, contenido, tipo_contenido):
        self.objeto[clave] = contenido

    def leer(self, clave):
        if clave not in self.objeto:
            raise AlmacenamientoNoEncontradoError("No se pudo leer el archivo del almacenamiento.")
        return self.objeto[clave]

    def borrar(self, clave):
        self.objeto.pop(clave, None)


def test_lee_de_b2_lo_que_aun_no_esta_en_azure_y_lo_copia():
    azure, b2 = MemoriaAlmacen(), MemoriaAlmacen({"viejo.pdf": b"%PDF viejo"})
    almacen = AlmacenamientoConRespaldoService(azure, b2)
    assert almacen.leer("viejo.pdf") == b"%PDF viejo"
    assert azure.objeto["viejo.pdf"] == b"%PDF viejo"
    almacen.guardar("nuevo.pdf", b"%PDF nuevo", "application/pdf")
    assert "nuevo.pdf" in azure.objeto and "nuevo.pdf" not in b2.objeto
    almacen.borrar("viejo.pdf")
    assert "viejo.pdf" not in azure.objeto and "viejo.pdf" not in b2.objeto
    with pytest.raises(AlmacenamientoNoEncontradoError):
        almacen.leer("no-existe.pdf")


@pytest.fixture
def entorno_limpio(monkeypatch):
    for nombre in ("ALMACENAMIENTO_PROVEEDOR", "ALMACENAMIENTO_ENDPOINT", "ALMACENAMIENTO_BUCKET", "ALMACENAMIENTO_KEY_ID",
                   "ALMACENAMIENTO_KEY", "AZURE_STORAGE_ACCOUNT", "AZURE_STORAGE_KEY", "AZURE_STORAGE_CONTAINER"):
        monkeypatch.delenv(nombre, raising=False)
    return monkeypatch


def _b2(monkeypatch):
    monkeypatch.setenv("ALMACENAMIENTO_ENDPOINT", "s3.us-west-004.backblazeb2.com")
    monkeypatch.setenv("ALMACENAMIENTO_BUCKET", "historias-de-usuario-documentos")
    monkeypatch.setenv("ALMACENAMIENTO_KEY_ID", "id-prueba")
    monkeypatch.setenv("ALMACENAMIENTO_KEY", "llave-prueba")


def _azure(monkeypatch):
    monkeypatch.setenv("ALMACENAMIENTO_PROVEEDOR", "azure")
    monkeypatch.setenv("AZURE_STORAGE_ACCOUNT", "historiasdoc")
    monkeypatch.setenv("AZURE_STORAGE_KEY", CLAVE)


def test_por_defecto_se_usa_b2(entorno_limpio):
    _b2(entorno_limpio)
    assert isinstance(almacenamiento_desde_entorno(), AlmacenamientoS3Service)


def test_con_azure_y_b2_configurados_b2_queda_de_respaldo(entorno_limpio):
    _b2(entorno_limpio)
    _azure(entorno_limpio)
    almacen = almacenamiento_desde_entorno()
    assert isinstance(almacen, AlmacenamientoConRespaldoService)
    assert isinstance(almacen.principal, AlmacenamientoAzureBlobService)
    assert almacen.bucket == "documentos-hu"


def test_azure_sin_b2_y_azure_sin_clave(entorno_limpio):
    _azure(entorno_limpio)
    assert isinstance(almacenamiento_desde_entorno(), AlmacenamientoAzureBlobService)
    entorno_limpio.delenv("AZURE_STORAGE_KEY")
    assert almacenamiento_desde_entorno() is None


@pytest.mark.parametrize(("cuenta", "clave", "contenedor"), [
    ("Cuenta_Con_Mayusculas!", CLAVE, None),
    ("historiasdoc", "no es base64 %%%", None),
    ("historiasdoc", CLAVE, "Contenedor_Invalido"),
])
def test_configuracion_invalida_no_se_usa(entorno_limpio, cuenta, clave, contenedor):
    entorno_limpio.setenv("AZURE_STORAGE_ACCOUNT", cuenta)
    entorno_limpio.setenv("AZURE_STORAGE_KEY", clave)
    if contenedor:
        entorno_limpio.setenv("AZURE_STORAGE_CONTAINER", contenedor)
    assert configuracion_blob_desde_entorno() is None


def test_la_configuracion_no_muestra_la_clave():
    assert CLAVE not in repr(_configuracion())
