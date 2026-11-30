"""Separación de funciones: quien inicia una historia no la aprueba (con la seguridad activa)."""
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from agentes.analista.api.errors import WorkflowApiError, install_error_handlers
from agentes.analista.api.routes import historias, repositorio as rutas_repositorio
from agentes.analista.api.routes.workflows import _validar_respuesta
from agentes.analista.api.sesion import exigir_separacion_de_funciones
from agentes.analista.core.workflow_models import POApprovalDecision, WorkflowStage
from agentes.analista.memory.repositorio import RepositorioHU
from agentes.seguridad.clave import FirmaSesion
from agentes.seguridad.repositorio_seguridad import RepositorioSeguridad

PO = {"id": "u-po", "nombre": "Product Owner", "acciones": ["historia.aprobar", "historia.devolver"]}


def test_quien_inicio_la_historia_no_la_aprueba():
    with pytest.raises(WorkflowApiError) as error:
        exigir_separacion_de_funciones("u-po", PO)
    assert error.value.status_code == 403 and "otra persona" in str(error.value)
    exigir_separacion_de_funciones("u-analista", PO)
    exigir_separacion_de_funciones(None, PO)  # historias anteriores a la regla: sin creador registrado


def _runtime(creador):
    snapshot = SimpleNamespace(current_stage=WorkflowStage.PO_APPROVAL)
    return SimpleNamespace(
        get=lambda _id: snapshot,
        pending_interrupt=lambda _id: {"interrupt_id": "i-1", "payload": {"kind": "product_owner_approval"}},
        metadatos=lambda _id: {"creado_por_usuario": creador},
    )


def _decision(decision):
    return SimpleNamespace(kind="po_approval", interrupt_id="i-1", response=SimpleNamespace(decision=decision))


def test_en_el_flujo_puede_devolver_su_historia_pero_no_aprobarla():
    runtime = _runtime("u-po")
    with pytest.raises(WorkflowApiError):
        _validar_respuesta(runtime, uuid4(), _decision(POApprovalDecision.APPROVE), PO, separar=True)
    assert _validar_respuesta(runtime, uuid4(), _decision(POApprovalDecision.RETURN_TO_ANALYST), PO, separar=True)
    # Sin seguridad (desarrollo local) no aplica.
    assert _validar_respuesta(runtime, uuid4(), _decision(POApprovalDecision.APPROVE), PO, separar=False)
    # Otra persona sí la aprueba.
    assert _validar_respuesta(_runtime("u-analista"), uuid4(), _decision(POApprovalDecision.APPROVE), PO, separar=True)


HU = {
    "titulo": "Vigencia de cobertura", "tipo_informacion": "Minuta", "requerimiento": "Ajustar la vigencia.",
    "historia": {"asA": "analista", "iWant": "ajustar la vigencia", "soThat": "sea consistente"},
    "criterios": [{"text": "Se valida al guardar", "given": "", "when": "", "then": ""}],
    "aclaraciones": [], "confirmo_anonimizada": True,
}


@pytest.fixture()
def api(tmp_path):
    repositorio = RepositorioHU(tmp_path / "separacion.db")
    seguridad = RepositorioSeguridad(repositorio.motor)
    seguridad.inicializar("admin", "clave-inicial-1")
    rol = {item["nombre"]: item["id"] for item in seguridad.listar_rol()}
    analista = seguridad.crear_usuario("ana", "Analista", "clave-ana-123", [rol["Analista de negocio"]])
    po = seguridad.crear_usuario("pedro", "PO", "clave-pedro-123", [rol["Product Owner"]])
    app = FastAPI()
    install_error_handlers(app)
    for modulo in (historias, rutas_repositorio):
        app.include_router(modulo.router, prefix="/api/analista")
    app.state.repositorio = repositorio
    app.state.seguridad = seguridad
    app.state.firma_sesion = FirmaSesion("semilla-prueba")
    cliente = TestClient(app)

    def como(usuario):
        return {"Authorization": f"Bearer {app.state.firma_sesion.emitir(usuario['id'])}"}

    return cliente, como, analista, po


def test_aprobar_por_fuera_del_flujo_exige_aprobar_y_que_no_sea_su_historia(api):
    cliente, como, analista, po = api
    historia_id = str(uuid4())
    creada = cliente.put(f"/api/analista/historias/{historia_id}", headers=como(po),
                         json={"id": historia_id, "title": "T", "status": "revisada"})
    assert creada.status_code == 200, creada.text
    hu = {**HU, "id": historia_id}
    # Quien solo edita no puede meterla al Repositorio de HU (sería aprobarla).
    assert cliente.post("/api/analista/repositorio/historias", headers=como(analista), json=hu).status_code == 403
    # El PO que la creó tampoco.
    propia = cliente.post("/api/analista/repositorio/historias", headers=como(po), json=hu)
    assert propia.status_code == 403 and "otra persona" in propia.json()["error"]["message"]


def test_otro_product_owner_si_la_aprueba(api):
    cliente, como, analista, po = api
    historia_id = str(uuid4())
    assert cliente.put(f"/api/analista/historias/{historia_id}", headers=como(analista),
                       json={"id": historia_id, "title": "T", "status": "revisada"}).status_code == 200
    aprobada = cliente.post("/api/analista/repositorio/historias", headers=como(po), json={**HU, "id": historia_id})
    assert aprobada.status_code == 201, aprobada.text
