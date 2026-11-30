"""El servidor, no el navegador, decide el autor, las fechas y el estado «aprobada» de una historia."""
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from agentes.analista.api.errors import install_error_handlers
from agentes.analista.api.routes import historias
from agentes.analista.memory.repositorio import RepositorioHU
from agentes.seguridad.clave import FirmaSesion
from agentes.historias.campos_servidor import EstadoNoPermitidoError, campos_del_servidor
from agentes.seguridad.repositorio_seguridad import RepositorioSeguridad


# --- Regla pura -----------------------------------------------------------------------------------------
def test_una_hu_nueva_lleva_el_autor_de_la_sesion_y_la_fecha_del_servidor():
    datos = {"id": "h", "status": "revisada", "createdBy": "Otra persona", "createdAt": "1999-01-01",
             "updatedBy": "Otra persona", "updatedAt": "1999-01-01"}
    guardada = campos_del_servidor(datos, previa=None, nombre="Ana", aprobada_en=None, fecha="2030-01-02")
    assert (guardada["createdBy"], guardada["createdAt"]) == ("Ana", "2030-01-02")
    assert (guardada["updatedBy"], guardada["updatedAt"]) == ("Ana", "2030-01-02")


def test_el_autor_original_no_se_puede_cambiar():
    previa = {"createdBy": "Ana", "createdAt": "2030-01-01", "status": "revisada"}
    guardada = campos_del_servidor({"createdBy": "Luis", "createdAt": "1999-01-01", "status": "revisada"},
                                   previa=previa, nombre="Luis", aprobada_en=None, fecha="2030-01-05")
    assert (guardada["createdBy"], guardada["createdAt"], guardada["updatedBy"]) == ("Ana", "2030-01-01", "Luis")


def test_sin_aprobacion_del_po_el_navegador_no_puede_marcarla_aprobada():
    with pytest.raises(EstadoNoPermitidoError, match="Product Owner"):
        campos_del_servidor({"status": "aprobada", "approvedAt": "2030-01-01"},
                            previa={"status": "revisada"}, nombre="Ana", aprobada_en=None)


def test_aprobada_por_el_po_sigue_aprobada_aunque_el_navegador_mande_otro_estado():
    guardada = campos_del_servidor({"status": "borrador", "repositorySynced": False}, previa={"status": "aprobada"},
                                   nombre="Ana", aprobada_en="2030-01-03T10:00:00+00:00")
    assert guardada["status"] == "aprobada" and guardada["repositorySynced"] is True
    assert guardada["approvedAt"] == "2030-01-03T10:00:00+00:00"


def test_un_estado_desconocido_no_se_guarda_y_sin_aprobar_no_queda_fecha_de_aprobacion():
    guardada = campos_del_servidor({"status": "firmada", "approvedAt": "x", "repositorySynced": True},
                                   previa={"status": "pendiente_de_informacion"}, nombre="Ana", aprobada_en=None)
    assert guardada["status"] == "pendiente_de_informacion"
    assert "approvedAt" not in guardada and guardada["repositorySynced"] is False


def test_una_hu_aprobada_antes_de_la_regla_conserva_su_estado():
    previa = {"status": "aprobada", "approvedAt": "2026-10-31", "repositorySynced": True}
    guardada = campos_del_servidor({"status": "aprobada"}, previa=previa, nombre="Ana", aprobada_en=None)
    assert (guardada["status"], guardada["approvedAt"]) == ("aprobada", "2026-10-31")


# --- API con seguridad ---------------------------------------------------------------------------------
@pytest.fixture()
def api(tmp_path):
    repositorio = RepositorioHU(tmp_path / "campos.db")
    seguridad = RepositorioSeguridad(repositorio.motor)
    seguridad.inicializar("admin", "clave-inicial-1")
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(historias.router, prefix="/api/analista")
    app.state.repositorio = repositorio
    app.state.seguridad = seguridad
    app.state.firma_sesion = FirmaSesion("semilla-prueba")
    cliente = TestClient(app)
    administrador = seguridad.listar_usuario()[0]
    cliente.headers["Authorization"] = f"Bearer {app.state.firma_sesion.emitir(administrador['id'])}"
    return cliente, repositorio, administrador


def test_la_api_pone_el_autor_de_la_sesion_y_rechaza_aprobar_por_fuera_del_flujo(api):
    cliente, repositorio, administrador = api
    historia_id = str(uuid4())
    ruta = f"/api/analista/historias/{historia_id}"
    creada = cliente.put(ruta, json={"id": historia_id, "title": "T", "status": "revisada", "createdBy": "Suplantada"})
    assert creada.status_code == 200, creada.text
    assert repositorio.obtener_historia(historia_id)["createdBy"] == administrador["nombre"]

    aprobada = cliente.put(ruta, json={"id": historia_id, "title": "T", "status": "aprobada"})
    assert aprobada.status_code == 403
    assert aprobada.json()["error"]["code"] == "PERMISO_DENEGADO"
    assert repositorio.obtener_historia(historia_id)["status"] == "revisada"

    # Con la aprobación en el Repositorio de HU (la escribe el flujo del PO), queda aprobada.
    repositorio.guardar_hu({"id": historia_id, "codigo": "HU-T-001", "titulo": "T", "tipo_informacion": "Minuta",
                            "requerimiento": "R", "historia": {"asA": "a", "iWant": "b", "soThat": "c"},
                            "criterios": [], "aclaraciones": []})
    assert cliente.put(ruta, json={"id": historia_id, "title": "T", "status": "aprobada"}).status_code == 200
    assert repositorio.obtener_historia(historia_id)["status"] == "aprobada"
