"""Sistemas: propuesta de fuentes desde el código, revisión del Product Owner, avisos de cambio y API."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from agentes.analista.api.errors import install_error_handlers
from agentes.analista.api.routes import sistemas as rutas_sistema
from agentes.analista.memory.repositorio import RepositorioHU
from agentes.conocimiento.repositorio_codigo import RepositorioCodigoError, ResultadoSincronizacion
from agentes.seguridad.catalogo import ACCION, LISTA_ROL_INICIAL
from agentes.seguridad.clave import FirmaSesion
from agentes.sistemas.extraccion import TIPO_GLOSARIO, TIPO_MODULO, TIPO_REGLA, humanizar, proponer_fuente
from agentes.sistemas.repositorio_sistema import RepositorioSistema
from agentes.sistemas.sistema_service import SIN_CODIGO, SistemaError, SistemaService

RAIZ = Path(__file__).resolve().parents[4]
EJEMPLO = RAIZ / "ejemplos" / "matricula_demo"


# --- Propuesta desde el código ---------------------------------------------------------------------
def test_proposes_rules_terms_and_modules_with_evidence_from_typescript():
    lista = proponer_fuente(EJEMPLO)
    regla = {p.clave: p for p in lista if p.tipo == TIPO_REGLA}
    glosario = {p.clave: p for p in lista if p.tipo == TIPO_GLOSARIO}
    modulo = {p.clave for p in lista if p.tipo == TIPO_MODULO}

    assert regla["MAXIMO_CREDITO_PERIODO"].valor == "18"
    assert regla["MAXIMO_CREDITO_PERIODO"].evidencia == "web/src/models/regla.ts · MAXIMO_CREDITO_PERIODO"
    assert "Máximo de créditos" in regla["MAXIMO_CREDITO_PERIODO"].texto  # toma el comentario del código
    assert glosario["estudiante"].texto.startswith("Datos: carne, nombre")
    assert glosario["estadoestudiante"].texto == "Valores: Activo, Inactivo, Suspendido."
    assert "opciontab" not in glosario  # tipos de la interfaz no son términos del negocio
    assert "web/src/services/notaService.ts" in modulo  # sale de mapa_dependencias.md


def test_proposes_from_csharp_and_python_too(tmp_path):
    (tmp_path / "Reglas.cs").write_text(
        "/// Tope de préstamos por persona.\npublic const int MAXIMO_PRESTAMO = 3;\n"
        "public class Prestamo\n{\n    public string Codigo { get; set; }\n    public DateTime Fecha { get; set; }\n}\n",
        encoding="utf-8")
    (tmp_path / "regla.py").write_text("# Días de préstamo.\nDIA_PRESTAMO = 15\n", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "x.ts").write_text("export const IGNORADA = 1", encoding="utf-8")
    lista = {(p.tipo, p.clave): p for p in proponer_fuente(tmp_path)}

    assert lista[(TIPO_REGLA, "MAXIMO_PRESTAMO")].valor == "3"
    assert lista[(TIPO_REGLA, "MAXIMO_PRESTAMO")].texto.startswith("Tope de préstamos por persona.")
    assert lista[(TIPO_REGLA, "DIA_PRESTAMO")].valor == "15"
    assert lista[(TIPO_GLOSARIO, "prestamo")].texto == "Datos: Codigo, Fecha."
    assert (TIPO_REGLA, "IGNORADA") not in lista


def test_humanizes_constant_and_type_names():
    assert humanizar("MAXIMO_CREDITO_PERIODO") == "Maximo credito periodo"
    assert humanizar("RegistroHistorial") == "Registro historial"


# --- Servicio --------------------------------------------------------------------------------------
@pytest.fixture()
def entorno(tmp_path):
    """Servicio con un «repositorio» que es una copia local del ejemplo; git nunca se ejecuta."""
    codigo = tmp_path / "codigo"
    shutil.copytree(EJEMPLO, codigo)
    estado = {"falla": False}

    def sincronizar(url, rama, destino):
        if estado["falla"]:
            raise RepositorioCodigoError("git no pudo descargar el repositorio (revise URL, rama y visibilidad).")
        return ResultadoSincronizacion(True, str(codigo), "copia local", "abc1234")

    repositorio = RepositorioHU(tmp_path / "sistemas.db")
    servicio = SistemaService(RepositorioSistema(repositorio.motor), project_root=RAIZ, sincronizador=sincronizar)
    return servicio, codigo, estado, repositorio


def _regla(detalle, clave):
    return next(f for f in detalle["fuentes"]["regla"] if f["clave"] == clave)


def test_register_review_and_publish_a_new_system(entorno):
    servicio, _, _, _ = entorno
    usuario = {"nombre": "Product Owner"}

    detalle = servicio.registrar({"nombre": "Biblioteca Demo", "repositorio_url": "https://github.com/org/biblioteca.git"}, usuario)

    assert detalle["estado"] == "borrador" and detalle["aparece_en_hu"] is False
    assert detalle["revision"]["nuevas"] > 0 and detalle["pendientes"] == detalle["revision"]["nuevas"]
    assert servicio.listar_activo() == []
    with pytest.raises(SistemaError, match="pendientes"):
        servicio.publicar(detalle["id"], usuario)

    for tipo in ("glosario", "regla", "modulo"):
        for fuente in detalle["fuentes"][tipo]:
            servicio.decidir(detalle["id"], fuente["id"], "aprobar" if tipo != "modulo" else "descartar", usuario)
    publicado = servicio.publicar(detalle["id"], usuario)

    assert publicado["estado"] == "activo" and publicado["publicado_por"] == "Product Owner"
    assert [s["nombre"] for s in servicio.listar_activo()] == ["Biblioteca Demo"]
    assert publicado["resumen"]["modulo"]["total"] == 0  # lo descartado no cuenta


def test_a_changed_constant_is_flagged_until_someone_decides(entorno):
    servicio, codigo, _, _ = entorno
    detalle = servicio.registrar({"nombre": "Matrícula", "repositorio_url": "https://github.com/org/matricula.git"}, None)
    regla = _regla(detalle, "MAXIMO_CREDITO_PERIODO")
    servicio.decidir(detalle["id"], regla["id"], "aprobar", None)

    archivo = codigo / "web" / "src" / "models" / "regla.ts"
    archivo.write_text(archivo.read_text(encoding="utf-8").replace("MAXIMO_CREDITO_PERIODO = 18", "MAXIMO_CREDITO_PERIODO = 20"),
                       encoding="utf-8")
    revisado = servicio.revisar_codigo(detalle["id"])
    cambiada = _regla(revisado, "MAXIMO_CREDITO_PERIODO")

    assert revisado["revision"]["cambios"] == 1 and revisado["cambios"] == 1
    assert cambiada["estado"] == "cambio" and cambiada["valor"] == "18" and cambiada["valor_codigo"] == "20"
    aceptada = servicio.decidir(detalle["id"], cambiada["id"], "aceptar_cambio", {"nombre": "PO"})
    assert aceptada["estado"] == "aprobada" and aceptada["valor"] == "20" and "20" in aceptada["texto"]

    # Si la constante desaparece, la regla aprobada también avisa.
    archivo.write_text(archivo.read_text(encoding="utf-8").replace("export const MAXIMO_CREDITO_PERIODO = 20\n", ""),
                       encoding="utf-8")
    quitada = _regla(servicio.revisar_codigo(detalle["id"]), "MAXIMO_CREDITO_PERIODO")
    assert quitada["estado"] == "cambio" and quitada["valor_codigo"] == SIN_CODIGO
    assert servicio.decidir(detalle["id"], quitada["id"], "aceptar_cambio", None)["estado"] == "descartada"


def test_editing_keeps_the_text_and_repeated_reviews_do_not_duplicate(entorno):
    servicio, _, _, _ = entorno
    detalle = servicio.registrar({"nombre": "Sistema A", "repositorio_url": "https://github.com/org/a.git"}, None)
    regla = _regla(detalle, "EDAD_MINIMA")
    editada = servicio.decidir(detalle["id"], regla["id"], "editar", None, "Edad mínima", "Se registra desde los 16 años.")
    assert editada["titulo"] == "Edad mínima" and editada["origen"] == "manual"

    total = sum(len(lista) for lista in detalle["fuentes"].values())
    otra = servicio.revisar_codigo(detalle["id"])
    assert otra["revision"]["nuevas"] == 0
    assert sum(len(lista) for lista in otra["fuentes"].values()) == total
    assert _regla(otra, "EDAD_MINIMA")["titulo"] == "Edad mínima"


def test_registration_validates_name_and_repository(entorno):
    servicio, _, estado, _ = entorno
    with pytest.raises(SistemaError, match="https"):
        servicio.registrar({"nombre": "X sistema", "repositorio_url": "http://github.com/org/x.git"}, None)
    with pytest.raises(SistemaError, match="credenciales"):
        servicio.registrar({"nombre": "X sistema", "repositorio_url": "https://usuario:clave@github.com/org/x.git"}, None)
    servicio.registrar({"nombre": "Repetido", "repositorio_url": "https://github.com/org/r.git"}, None)
    with pytest.raises(SistemaError, match="Ya existe"):
        servicio.registrar({"nombre": "repetido", "repositorio_url": "https://github.com/org/r.git"}, None)

    estado["falla"] = True
    sin_codigo = servicio.registrar({"nombre": "Sin acceso", "repositorio_url": "https://github.com/org/privado.git"}, None)
    assert "No se pudo leer el código" in sin_codigo["revision"]["aviso"] and sin_codigo["pendientes"] == 0


def test_new_database_seeds_matricula_demo_published_with_reviewed_sources(entorno):
    servicio, _, _, _ = entorno
    servicio.sembrar_matricula()
    servicio.sembrar_matricula()  # no se duplica

    [sistema] = servicio.listar()
    assert sistema["nombre"] == "Matrícula Demo" and sistema["aparece_en_hu"] is True and sistema["pendientes"] == 0
    detalle = servicio.obtener(sistema["id"])
    regla = _regla(detalle, "RN-MAT-01")
    assert regla["simbolo"] == "MAXIMO_CREDITO_PERIODO" and regla["valor"] == "18"
    assert sistema["resumen"]["glosario"]["aprobadas"] >= 30

    # Revisar el código no duplica lo aprobado: solo propone lo que las fuentes no tenían.
    revisado = servicio.revisar_codigo(sistema["id"])
    assert revisado["revision"]["cambios"] == 0
    assert all(f["clave"] not in ("MAXIMO_CREDITO_PERIODO", "EDAD_MINIMA") for f in revisado["fuentes"]["regla"])


# --- API -------------------------------------------------------------------------------------------
@pytest.fixture()
def api(entorno):
    from agentes.seguridad.repositorio_seguridad import RepositorioSeguridad

    servicio, _, _, repositorio = entorno
    seguridad = RepositorioSeguridad(repositorio.motor)
    seguridad.inicializar("admin", "clave-inicial-1")
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(rutas_sistema.router, prefix="/api/analista")
    app.state.repositorio = repositorio
    app.state.seguridad = seguridad
    app.state.firma_sesion = FirmaSesion("semilla-prueba")
    app.state.sistemas = servicio
    cliente = TestClient(app)
    token = app.state.firma_sesion.emitir(seguridad.listar_usuario()[0]["id"])
    cliente.headers["Authorization"] = f"Bearer {token}"
    return cliente, seguridad


def test_api_registers_reviews_and_publishes(api):
    cliente, _ = api
    base = "/api/analista/sistemas"
    invalido = cliente.post(base, json={"nombre": "X", "repositorio_url": "https://github.com/org/x.git"})
    assert invalido.status_code == 422

    creado = cliente.post(base, json={"nombre": "Biblioteca Demo", "repositorio_url": "https://github.com/org/b.git"})
    assert creado.status_code == 201, creado.text
    detalle = creado.json()
    assert cliente.get(f"{base}/activos").json() == {"sistemas": []}

    rechazo = cliente.post(f"{base}/{detalle['id']}/publicar")
    assert rechazo.status_code == 400 and "pendientes" in rechazo.json()["error"]["message"]
    for tipo in ("glosario", "regla", "modulo"):
        for fuente in detalle["fuentes"][tipo]:
            respuesta = cliente.patch(f"{base}/{detalle['id']}/fuentes/{fuente['id']}", json={"accion": "aprobar"})
            assert respuesta.status_code == 200
    assert cliente.post(f"{base}/{detalle['id']}/publicar").json()["estado"] == "activo"
    assert [s["nombre"] for s in cliente.get(f"{base}/activos").json()["sistemas"]] == ["Biblioteca Demo"]
    assert cliente.get(f"{base}/00000000-0000-0000-0000-000000000000").status_code == 404


def test_api_requires_the_sistema_actions(api):
    cliente, seguridad = api
    acciones_po = dict((nombre, lista) for nombre, _, lista in LISTA_ROL_INICIAL)["Product Owner"]
    assert ACCION.SISTEMA_FUENTE_APROBAR in acciones_po and ACCION.SISTEMA_ADMINISTRAR not in acciones_po

    rol = next(r for r in seguridad.listar_rol() if r["nombre"] == "Consulta")
    usuario = seguridad.crear_usuario("consulta", "Consulta", "clave-segura-1", [rol["id"]])
    cliente.headers["Authorization"] = f"Bearer {cliente.app.state.firma_sesion.emitir(usuario['id'])}"
    assert cliente.get("/api/analista/sistemas").status_code == 403
    assert cliente.get("/api/analista/sistemas/activos").status_code == 200
    assert cliente.post("/api/analista/sistemas", json={"nombre": "Otro", "repositorio_url": "https://github.com/o/x.git"}).status_code == 403
