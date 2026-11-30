"""Documentos de la HU: la firmada, las adendas con su lección y la HU firmada cerrada a cambios."""
from __future__ import annotations

import io
import zipfile
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from agentes.analista.api.errors import install_error_handlers
from agentes.analista.api.routes import documentos, historias, repositorio as rutas_repositorio
from agentes.analista.memory.repositorio import RepositorioHU
from agentes.documentos.almacenamiento_service import (
    AlmacenamientoError, ConfiguracionAlmacenamiento, configuracion_desde_entorno,
)
from agentes.documentos.documento_service import DocumentoError, DocumentoService
from agentes.documentos.repositorio_documento import RepositorioDocumento
from agentes.documentos.validacion import DocumentoInvalidoError, nombre_seguro, validar_documento
from agentes.seguridad.catalogo import ACCION, LISTA_ROL_INICIAL
from agentes.seguridad.clave import FirmaSesion


# --- Archivos de prueba ------------------------------------------------------------------------------
def _office(principal: str, *, macros: bool = False) -> bytes:
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w") as archivo:
        archivo.writestr("[Content_Types].xml", "<Types/>")
        archivo.writestr(principal, "<documento/>")
        if macros:
            archivo.writestr("word/vbaProject.bin", b"macro")
    return memoria.getvalue()


PDF = b"%PDF-1.7\nHU firmada de prueba\n%%EOF"
DOCX = _office("word/document.xml")
XLSX = _office("xl/workbook.xml")


class _AlmacenamientoMemoria:
    """Hace de Backblaze B2 en las pruebas."""

    def __init__(self, *, falla: bool = False) -> None:
        self.objeto: dict[str, bytes] = {}
        self.falla = falla

    def guardar(self, clave, contenido, tipo_contenido):
        if self.falla:
            raise AlmacenamientoError("No se pudo guardar el archivo en el almacenamiento. Intente de nuevo.")
        self.objeto[clave] = contenido

    def leer(self, clave):
        return self.objeto[clave]

    def borrar(self, clave):
        self.objeto.pop(clave, None)


# --- Validación de archivos --------------------------------------------------------------------------
@pytest.mark.parametrize(("nombre", "contenido", "formato"), [
    ("HU firmada.pdf", PDF, "PDF"), ("Adenda.docx", DOCX, "Word"), ("Datos.XLSX", XLSX, "Excel"),
])
def test_acepta_pdf_word_y_excel(nombre, contenido, formato):
    assert validar_documento(nombre, contenido).nombre == formato


@pytest.mark.parametrize(("nombre", "contenido", "mensaje"), [
    ("HU.docm", DOCX, "macros"),
    ("HU.docx", _office("word/document.xml", macros=True), "macros"),
    ("HU.doc", b"\xd0\xcf\x11\xe0", "antiguo"),
    ("HU.png", b"\x89PNG", "Solo se aceptan"),
    ("HU.pdf", b"no soy un pdf", "no lo es"),
    ("HU.xlsx", DOCX, "no lo es"),
    ("HU.docx", b"PK\x03\x04roto", "dañado"),
    ("HU.pdf", b"", "vacío"),
])
def test_rechaza_lo_que_no_es_pdf_word_o_excel(nombre, contenido, mensaje):
    with pytest.raises(DocumentoInvalidoError, match=mensaje):
        validar_documento(nombre, contenido)


def test_rechaza_archivos_de_mas_de_10_mb(monkeypatch):
    monkeypatch.setenv("DOCUMENTO_TAMANO_MAXIMO_MB", "1")
    with pytest.raises(DocumentoInvalidoError) as error:
        validar_documento("grande.pdf", b"%PDF-" + b"0" * (1024 * 1024))
    assert error.value.demasiado_grande


def test_nombre_seguro_quita_rutas_y_caracteres_de_control():
    assert nombre_seguro("C:\\carpeta\\HU\x00 firmada.pdf") == "HU firmada.pdf"
    assert nombre_seguro("../../etc/passwd") == "passwd"
    largo = nombre_seguro("a" * 300 + ".pdf")
    assert len(largo) == 150 and largo.endswith(".pdf")


def test_configuracion_de_backblaze_desde_el_entorno(monkeypatch):
    for nombre in ("ALMACENAMIENTO_ENDPOINT", "ALMACENAMIENTO_BUCKET", "ALMACENAMIENTO_KEY_ID", "ALMACENAMIENTO_KEY"):
        monkeypatch.delenv(nombre, raising=False)
    assert configuracion_desde_entorno() is None
    monkeypatch.setenv("ALMACENAMIENTO_ENDPOINT", "s3.us-west-004.backblazeb2.com")
    monkeypatch.setenv("ALMACENAMIENTO_BUCKET", "historias-de-usuario-documentos")
    monkeypatch.setenv("ALMACENAMIENTO_KEY_ID", "id-prueba")
    monkeypatch.setenv("ALMACENAMIENTO_KEY", "llave-prueba")
    configuracion = configuracion_desde_entorno()
    assert configuracion.endpoint == "https://s3.us-west-004.backblazeb2.com"
    assert configuracion.region == "us-west-004"
    assert ConfiguracionAlmacenamiento("https://cuenta.r2.cloudflarestorage.com", "b", "i", "k").region == "auto"


# --- Reglas del servicio -----------------------------------------------------------------------------
@pytest.fixture()
def entorno(tmp_path):
    repositorio = RepositorioHU(tmp_path / "doc.db")
    almacen = _AlmacenamientoMemoria()
    servicio = DocumentoService(repositorio, RepositorioDocumento(repositorio.motor), almacen)
    return repositorio, servicio, almacen


def _hu_aprobada(repositorio: RepositorioHU, *, status: str = "aprobada") -> str:
    historia_id = str(uuid4())
    repositorio.guardar_historia(historia_id, {"id": historia_id, "title": "Fecha de vencimiento", "status": status,
                                               "revision": 2, "bitacora": []})
    repositorio.guardar_hu({
        "id": historia_id, "codigo": "HU-POL-RES-001", "titulo": "Fecha de vencimiento", "tipo_informacion": "Minuta",
        "requerimiento": "Mostrar la fecha", "historia": {"asA": "a", "iWant": "b", "soThat": "c"},
        "criterios": [], "aclaraciones": [],
    })
    return historia_id


USUARIO = {"id": "u-po", "nombre": "Product Owner de prueba"}
ADENDA = {"motivo": "Se corrige el nombre de la pantalla en el criterio 2.",
          "leccion": "Confirmar con Negocio el nombre exacto de cada pantalla antes de aprobar.",
          "categoria": "Datos requeridos"}


def test_al_subir_la_firmada_la_hu_queda_firmada(entorno):
    repositorio, servicio, almacen = entorno
    historia_id = _hu_aprobada(repositorio)
    assert servicio.resumen(historia_id) == {"firmada": False, "firmada_en": None, "adendas": 0}

    documento = servicio.subir_firmada(historia_id, nombre="HU firmada.pdf", contenido=PDF, usuario=USUARIO)

    assert (documento["tipo"], documento["formato"], documento["revision"]) == ("firmada", "PDF", 2)
    assert documento["subido_por"] == "Product Owner de prueba"
    assert "clave" not in documento
    assert list(almacen.objeto) == [f"historias/{historia_id}/{documento['id']}.pdf"]
    assert servicio.resumen(historia_id)["firmada"] is True
    with pytest.raises(DocumentoError, match="ya tiene su documento firmado"):
        servicio.subir_firmada(historia_id, nombre="otra.pdf", contenido=PDF + b"x", usuario=USUARIO)


def test_solo_una_hu_aprobada_se_firma(entorno):
    repositorio, servicio, _ = entorno
    historia_id = _hu_aprobada(repositorio, status="revisada")
    with pytest.raises(DocumentoError, match="aprobada"):
        servicio.subir_firmada(historia_id, nombre="HU.pdf", contenido=PDF, usuario=USUARIO)


def test_la_adenda_exige_firmada_y_leccion_y_la_leccion_queda_aprobada(entorno):
    repositorio, servicio, _ = entorno
    historia_id = _hu_aprobada(repositorio)
    with pytest.raises(DocumentoError, match="HU firmada"):
        servicio.subir_adenda(historia_id, nombre="Adenda.docx", contenido=DOCX, usuario=USUARIO, **ADENDA)
    servicio.subir_firmada(historia_id, nombre="HU firmada.pdf", contenido=PDF, usuario=USUARIO)
    with pytest.raises(DocumentoError, match="lección aprendida es obligatoria"):
        servicio.subir_adenda(historia_id, nombre="Adenda.docx", contenido=DOCX, usuario=USUARIO,
                              **{**ADENDA, "leccion": " "})
    with pytest.raises(DocumentoError, match="datos personales"):
        servicio.subir_adenda(historia_id, nombre="Adenda.docx", contenido=DOCX, usuario=USUARIO,
                              **{**ADENDA, "motivo": "Escribirle a ana.perez@correo.com para confirmar."})

    adenda = servicio.subir_adenda(historia_id, nombre="Adenda.docx", contenido=DOCX, usuario=USUARIO, **ADENDA)

    assert (adenda["tipo"], adenda["formato"], adenda["leccion"]) == ("adenda", "Word", ADENDA["leccion"])
    [leccion] = repositorio.listar_lecciones("aprobada")
    assert (leccion["pregunta_sugerida"], leccion["categoria"]) == (ADENDA["leccion"], "Datos requeridos")
    [cambio] = repositorio.listar_cambios(historia_id)
    assert cambio["clasificacion"] == "adenda" and cambio["solicitud"].startswith("Adenda de forma:")
    assert servicio.resumen(historia_id)["adendas"] == 1
    assert [item["tipo"] for item in servicio.listar(historia_id)["documentos"]] == ["firmada", "adenda"]


def test_no_acepta_el_mismo_archivo_dos_veces(entorno):
    repositorio, servicio, _ = entorno
    historia_id = _hu_aprobada(repositorio)
    servicio.subir_firmada(historia_id, nombre="HU.pdf", contenido=PDF, usuario=USUARIO)
    with pytest.raises(DocumentoError, match="ya está adjunto"):
        servicio.subir_adenda(historia_id, nombre="copia.pdf", contenido=PDF, usuario=USUARIO, **ADENDA)


def test_si_el_almacenamiento_falla_no_queda_nada_a_medias(tmp_path):
    repositorio = RepositorioHU(tmp_path / "falla.db")
    servicio = DocumentoService(repositorio, RepositorioDocumento(repositorio.motor), _AlmacenamientoMemoria(falla=True))
    historia_id = _hu_aprobada(repositorio)
    with pytest.raises(DocumentoError) as error:
        servicio.subir_firmada(historia_id, nombre="HU.pdf", contenido=PDF, usuario=USUARIO)
    assert error.value.codigo == "ALMACENAMIENTO_NO_DISPONIBLE"
    assert servicio.listar(historia_id)["documentos"] == []
    sin_configurar = DocumentoService(repositorio, RepositorioDocumento(repositorio.motor), None)
    assert sin_configurar.listar(historia_id)["almacenamiento_configurado"] is False
    with pytest.raises(DocumentoError, match="no está configurado"):
        sin_configurar.subir_firmada(historia_id, nombre="HU.pdf", contenido=PDF, usuario=USUARIO)


def test_descargar_y_eliminar_queda_registrado(entorno):
    repositorio, servicio, almacen = entorno
    historia_id = _hu_aprobada(repositorio)
    firmada = servicio.subir_firmada(historia_id, nombre="HU.pdf", contenido=PDF, usuario=USUARIO)
    adenda = servicio.subir_adenda(historia_id, nombre="Datos.xlsx", contenido=XLSX, usuario=USUARIO, **ADENDA)

    documento, contenido = servicio.descargar(historia_id, firmada["id"])
    assert contenido == PDF and documento["tipo_contenido"] == "application/pdf"
    with pytest.raises(DocumentoError, match="tiene adendas"):
        servicio.eliminar(historia_id, firmada["id"], usuario=USUARIO)

    servicio.eliminar(historia_id, adenda["id"], usuario=USUARIO)
    servicio.eliminar(historia_id, firmada["id"], usuario=USUARIO)

    assert almacen.objeto == {}
    assert servicio.resumen(historia_id)["firmada"] is False
    eliminado = servicio.documentos.obtener(firmada["id"])
    assert eliminado["eliminado_por"] == "Product Owner de prueba" and eliminado["eliminado_en"]
    with pytest.raises(DocumentoError, match="no existe"):
        servicio.descargar(historia_id, firmada["id"])


def test_un_archivo_alterado_en_el_almacenamiento_no_se_entrega(entorno):
    repositorio, servicio, almacen = entorno
    historia_id = _hu_aprobada(repositorio)
    firmada = servicio.subir_firmada(historia_id, nombre="HU.pdf", contenido=PDF, usuario=USUARIO)
    almacen.objeto[next(iter(almacen.objeto))] = b"%PDF-otro"
    with pytest.raises(DocumentoError, match="no coincide"):
        servicio.descargar(historia_id, firmada["id"])


def test_una_hu_firmada_solo_cambia_su_bitacora(entorno):
    repositorio, servicio, _ = entorno
    historia_id = _hu_aprobada(repositorio)
    actual = repositorio.obtener_historia(historia_id)
    servicio.exigir_contenido_sin_cambio(historia_id, {**actual, "title": "Cambiado"})  # sin firmar: se puede
    servicio.subir_firmada(historia_id, nombre="HU.pdf", contenido=PDF, usuario=USUARIO)

    servicio.exigir_contenido_sin_cambio(historia_id, {**actual, "bitacora": [{"texto": "Nota"}], "updatedAt": "x"})
    with pytest.raises(DocumentoError) as error:
        servicio.exigir_contenido_sin_cambio(historia_id, {**actual, "title": "Cambiado", "revision": 3})
    assert error.value.codigo == "HU_FIRMADA"


# --- API -------------------------------------------------------------------------------------------
@pytest.fixture()
def api(tmp_path):
    from agentes.seguridad.repositorio_seguridad import RepositorioSeguridad

    repositorio = RepositorioHU(tmp_path / "api.db")
    seguridad = RepositorioSeguridad(repositorio.motor)
    seguridad.inicializar("admin", "clave-inicial-1")
    app = FastAPI()
    install_error_handlers(app)
    for modulo in (documentos, historias, rutas_repositorio):
        app.include_router(modulo.router, prefix="/api/analista")
    app.state.repositorio = repositorio
    app.state.seguridad = seguridad
    app.state.firma_sesion = FirmaSesion("semilla-prueba")
    app.state.documentos = DocumentoService(repositorio, RepositorioDocumento(repositorio.motor), _AlmacenamientoMemoria())
    cliente = TestClient(app)
    token = cliente.app.state.firma_sesion.emitir(seguridad.listar_usuario()[0]["id"])
    cliente.headers["Authorization"] = f"Bearer {token}"
    return cliente, repositorio, seguridad


def test_la_api_sube_lista_descarga_y_protege_la_hu_firmada(api):
    cliente, repositorio, _ = api
    historia_id = _hu_aprobada(repositorio)
    base = f"/api/analista/historias/{historia_id}/documentos"

    invalido = cliente.post(base, data={"tipo": "firmada"}, files={"archivo": ("HU.docm", DOCX)})
    assert invalido.status_code == 400 and invalido.json()["error"]["code"] == "DOCUMENTO_INVALIDO"
    subida = cliente.post(base, data={"tipo": "firmada"}, files={"archivo": ("HU firmada ñ.pdf", PDF, "application/pdf")})
    assert subida.status_code == 201, subida.text
    documento = subida.json()

    lista = cliente.get(base).json()
    assert lista["resumen"]["firmada"] is True and lista["tamano_maximo_mb"] == 10
    assert [item["id"] for item in lista["documentos"]] == [documento["id"]]
    archivo = cliente.get(f"{base}/{documento['id']}/archivo")
    assert archivo.content == PDF
    assert "filename*=UTF-8''HU%20firmada%20%C3%B1.pdf" in archivo.headers["content-disposition"]

    # La lista de historias dice que está firmada; el resumen no se guarda con la historia.
    [historia] = cliente.get("/api/analista/historias").json()
    assert historia["documentos"] == {"firmada": True, "firmada_en": historia["documentos"]["firmada_en"], "adendas": 0}
    actual = repositorio.obtener_historia(historia_id)
    nota = cliente.put(f"/api/analista/historias/{historia_id}", json={**actual, "bitacora": [{"texto": "Nota"}],
                                                                       "documentos": {"firmada": True}})
    assert nota.status_code == 200 and "documentos" not in repositorio.obtener_historia(historia_id)

    # Cerrada a revisiones, cambios y eliminación.
    revision = cliente.put(f"/api/analista/historias/{historia_id}", json={**actual, "revision": 3})
    assert revision.status_code == 409 and revision.json()["error"]["code"] == "HU_FIRMADA"
    cambio = cliente.post("/api/analista/repositorio/cambios", json={
        "hu_id": historia_id, "solicitud": "Cambiar la regla", "clasificacion": "cambio_alcance"})
    assert cambio.status_code == 409
    assert cliente.delete(f"/api/analista/historias/{historia_id}").status_code == 409
    assert cliente.delete(f"/api/analista/repositorio/historias/{historia_id}").status_code == 409

    adenda = cliente.post(base, data={"tipo": "adenda", **ADENDA}, files={"archivo": ("Adenda.xlsx", XLSX)})
    assert adenda.status_code == 201, adenda.text
    assert cliente.delete(f"{base}/{documento['id']}").status_code == 409  # primero las adendas
    assert cliente.delete(f"{base}/{adenda.json()['id']}").status_code == 204


def test_subir_y_eliminar_piden_sus_acciones(api):
    cliente, repositorio, seguridad = api
    consulta = next(rol for rol in seguridad.listar_rol() if rol["nombre"] == "Consulta")
    usuario = seguridad.crear_usuario("luis", "Luis", "clave-luis-1", [consulta["id"]])
    cliente.headers["Authorization"] = f"Bearer {cliente.app.state.firma_sesion.emitir(usuario['id'])}"
    historia_id = _hu_aprobada(repositorio)
    base = f"/api/analista/historias/{historia_id}/documentos"
    assert cliente.get(base).status_code == 200  # ver es de quien ve historias
    negado = cliente.post(base, data={"tipo": "firmada"}, files={"archivo": ("HU.pdf", PDF)})
    assert negado.status_code == 403
    assert "Adjuntar la HU firmada" in negado.json()["error"]["message"]


def test_el_product_owner_adjunta_y_solo_el_administrador_elimina():
    roles = {nombre: acciones for nombre, _, acciones in LISTA_ROL_INICIAL}
    assert ACCION.HISTORIA_DOCUMENTO_ADJUNTAR in roles["Product Owner"]
    assert ACCION.HISTORIA_DOCUMENTO_ELIMINAR not in roles["Product Owner"]
    assert ACCION.HISTORIA_DOCUMENTO_ELIMINAR in roles["Administrador"]


def test_la_firma_s3_es_la_de_aws_signature_v4():
    """Vector comprobado contra botocore (S3SigV4Auth) con la misma fecha, credenciales y contenido."""
    from datetime import UTC, datetime

    from agentes.documentos.almacenamiento_service import AlmacenamientoS3Service

    servicio = AlmacenamientoS3Service(
        ConfiguracionAlmacenamiento("https://s3.us-west-004.backblazeb2.com", "historias-de-usuario-documentos", "AKID", "SECRETO"),
        reloj=lambda: datetime(2026, 11, 30, 6, 38, 1, tzinfo=UTC))
    ruta = servicio.ruta("historias/abc/def.pdf")
    assert ruta == "/historias-de-usuario-documentos/historias/abc/def.pdf"
    firma = servicio.firmar("PUT", ruta, b"%PDF-prueba")
    assert firma["Authorization"] == (
        "AWS4-HMAC-SHA256 Credential=AKID/20261130/us-west-004/s3/aws4_request, "
        "SignedHeaders=host;x-amz-content-sha256;x-amz-date, "
        "Signature=54523f55087506689fc4b94a6b01c5d1338d758505f7a15b2e1c895fdbc87599")


def test_el_cliente_s3_guarda_lee_y_borra_en_el_bucket():
    import httpx

    from agentes.documentos.almacenamiento_service import AlmacenamientoS3Service

    recibido = []
    objeto = {}

    def responder(peticion: httpx.Request) -> httpx.Response:
        recibido.append((peticion.method, peticion.url.path, peticion.headers.get("authorization", "")[:16]))
        if peticion.method == "PUT":
            objeto[peticion.url.path] = peticion.content
            return httpx.Response(200)
        if peticion.method == "GET":
            return httpx.Response(200, content=objeto[peticion.url.path]) if peticion.url.path in objeto else httpx.Response(404)
        return httpx.Response(204)

    servicio = AlmacenamientoS3Service(
        ConfiguracionAlmacenamiento("https://s3.us-west-004.backblazeb2.com", "historias-de-usuario-documentos", "id", "llave"),
        transporte=httpx.MockTransport(responder))
    servicio.guardar("historias/x/y.pdf", PDF, "application/pdf")
    assert servicio.leer("historias/x/y.pdf") == PDF
    servicio.borrar("historias/x/y.pdf")
    assert recibido[0] == ("PUT", "/historias-de-usuario-documentos/historias/x/y.pdf", "AWS4-HMAC-SHA256")
    with pytest.raises(AlmacenamientoError, match="No se pudo leer"):
        servicio.leer("historias/x/otra.pdf")
