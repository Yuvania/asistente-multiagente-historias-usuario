"""Sistemas: fuentes generadas desde el código (sin aprobación), cambios a mano y API."""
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
from agentes.sistemas.sistema_service import SistemaError, SistemaService

RAIZ = Path(__file__).resolve().parents[4]
EJEMPLO = RAIZ / "ejemplos" / "matricula_demo"


# --- Propuesta desde el código ---------------------------------------------------------------------
def test_proposes_rules_terms_and_modules_with_evidence_from_typescript():
    lista = proponer_fuente(EJEMPLO)
    regla = {p.clave: p for p in lista if p.tipo == TIPO_REGLA}
    glosario = {p.clave: p for p in lista if p.tipo == TIPO_GLOSARIO}
    assert not [p for p in lista if p.tipo == TIPO_MODULO]  # los módulos no se copian: el Asesor lee el código

    assert regla["MAXIMO_CREDITO_PERIODO"].valor == "18"
    assert regla["MAXIMO_CREDITO_PERIODO"].evidencia == "web/src/models/regla.ts · MAXIMO_CREDITO_PERIODO"
    assert "Máximo de créditos" in regla["MAXIMO_CREDITO_PERIODO"].texto  # toma el comentario del código
    assert glosario["estudiante"].texto.startswith("Incluye: carne, nombre")
    assert "fecha nacimiento" in glosario["estudiante"].texto  # campos en palabras, sin camelCase
    assert glosario["estadoestudiante"].texto == "Puede ser: Activo, Inactivo, Suspendido."
    assert "datoestudiante" not in glosario  # Pick<…> deriva de otro tipo: no es un término
    assert "Valor actual: 18." in regla["MAXIMO_CREDITO_PERIODO"].texto
    assert "opciontab" not in glosario  # tipos de la interfaz no son términos del negocio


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
    assert lista[(TIPO_GLOSARIO, "prestamo")].texto == "Incluye: codigo, fecha."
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
    servicio = SistemaService(RepositorioSistema(repositorio.motor), project_root=RAIZ, sincronizador=sincronizar,
                              resumen_hu=repositorio.resumen_hu_de_sistema)
    return servicio, codigo, estado, repositorio


def _fuente(detalle, tipo, titulo):
    return next(f for f in detalle["fuentes"][tipo] if f["titulo"] == titulo)


def _titulos(detalle, tipo):
    return [f["titulo"] for f in detalle["fuentes"][tipo]]


def test_un_sistema_nuevo_queda_activo_con_sus_fuentes_vigentes(entorno):
    servicio, _, _, _ = entorno
    detalle = servicio.registrar({"nombre": "Biblioteca Demo", "repositorio_url": "https://github.com/org/biblioteca.git"},
                                 {"nombre": "Product Owner"})

    assert detalle["estado"] == "activo" and detalle["aparece_en_hu"] is True
    assert detalle["revision"]["nuevas"] > 0
    assert [s["nombre"] for s in servicio.listar_activo()] == ["Biblioteca Demo"]
    assert detalle["resumen"]["glosario"]["total"] == len(detalle["fuentes"]["glosario"]) > 0
    termino = _fuente(detalle, "glosario", "Estudiante")
    # Solo lo que ve la persona: sin evidencia, símbolo ni confianza.
    assert set(termino) == {"id", "tipo", "titulo", "texto", "origen"} and termino["origen"] == "codigo"


def test_revisar_el_codigo_actualiza_lo_generado_y_no_toca_lo_manual(entorno):
    servicio, codigo, _, _ = entorno
    detalle = servicio.registrar({"nombre": "Matrícula", "repositorio_url": "https://github.com/org/matricula.git"}, None)
    sistema_id = detalle["id"]
    editada = servicio.editar_fuente(sistema_id, _fuente(detalle, "regla", "Edad minima")["id"],
                                     "Edad mínima", "Se registra desde los 16 años.", None)
    assert editada["origen"] == "manual"
    servicio.eliminar_fuente(sistema_id, _fuente(detalle, "glosario", "Curso")["id"], None)
    servicio.crear_fuente(sistema_id, "glosario", "Matrícula extraordinaria", "Matrícula fuera del período ordinario.", None)

    archivo = codigo / "web" / "src" / "models" / "regla.ts"
    texto = archivo.read_text(encoding="utf-8")
    texto = texto.replace("MAXIMO_CREDITO_PERIODO = 18", "MAXIMO_CREDITO_PERIODO = 20")
    texto = texto.replace("export const EDAD_MINIMA", "export const EDAD_MINIMA_REGISTRO")
    archivo.write_text(texto + "\nexport const MAXIMO_RETIRO = 2\n", encoding="utf-8")
    revisado = servicio.revisar_codigo(sistema_id)

    assert revisado["revision"]["nuevas"] >= 1 and revisado["revision"]["actualizadas"] >= 1
    assert "20" in _fuente(revisado, "regla", "Maximo credito periodo")["texto"]  # lo generado se actualiza
    assert "Maximo retiro" in _titulos(revisado, "regla")  # lo nuevo se agrega
    # Lo editado a mano no se toca aunque su constante cambió de nombre.
    assert _fuente(revisado, "regla", "Edad mínima")["texto"] == "Se registra desde los 16 años."
    assert "Curso" not in _titulos(revisado, "glosario")  # lo eliminado no vuelve
    assert "Matrícula extraordinaria" in _titulos(revisado, "glosario")  # lo manual se conserva


def test_no_duplica_un_termino_que_ya_existe_con_el_mismo_nombre(entorno):
    servicio, codigo, _, _ = entorno
    detalle = servicio.registrar({"nombre": "Sistema A", "repositorio_url": "https://github.com/org/a.git"}, None)
    total = len(detalle["fuentes"]["glosario"])
    with pytest.raises(SistemaError, match="Ya existe"):
        servicio.crear_fuente(detalle["id"], "glosario", "ESTUDIANTE", "Persona matriculada.", None)

    # Un término manual con el mismo nombre que un tipo nuevo del código: el código no lo duplica.
    servicio.crear_fuente(detalle["id"], "glosario", "Beca", "Descuento sobre la matrícula.", None)
    modelo = codigo / "web" / "src" / "models" / "beca.ts"
    modelo.write_text("export interface Beca {\n  porcentaje: number;\n}\n", encoding="utf-8")
    revisado = servicio.revisar_codigo(detalle["id"])
    assert _titulos(revisado, "glosario").count("Beca") == 1
    assert _fuente(revisado, "glosario", "Beca")["texto"] == "Descuento sobre la matrícula."
    assert len(revisado["fuentes"]["glosario"]) == total + 1


def test_si_el_codigo_no_trae_nada_no_se_borra_lo_que_habia(entorno):
    servicio, codigo, estado, _ = entorno
    detalle = servicio.registrar({"nombre": "Sistema B", "repositorio_url": "https://github.com/org/b.git"}, None)
    total = sum(len(lista) for lista in detalle["fuentes"].values())
    estado["falla"] = True
    fallo = servicio.revisar_codigo(detalle["id"])
    assert "No se pudo leer el código" in fallo["revision"]["aviso"]
    assert sum(len(lista) for lista in fallo["fuentes"].values()) == total


def test_validaciones_al_agregar_y_editar(entorno):
    servicio, _, _, _ = entorno
    detalle = servicio.registrar({"nombre": "Sistema C", "repositorio_url": "https://github.com/org/c.git"}, None)
    with pytest.raises(SistemaError, match="término"):
        servicio.crear_fuente(detalle["id"], "glosario", " ", "Texto suficiente.", None)
    with pytest.raises(SistemaError, match="descripción"):
        servicio.crear_fuente(detalle["id"], "glosario", "Aula", "", None)
    with pytest.raises(SistemaError, match="no existe"):
        servicio.eliminar_fuente(detalle["id"], "00000000-0000-0000-0000-000000000000", None)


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
    assert "No se pudo leer el código" in sin_codigo["revision"]["aviso"]


def test_new_database_seeds_matricula_demo_from_its_code(entorno, monkeypatch):
    """La carga inicial sale del código, como cualquier sistema: nadie prepara fuentes a mano."""
    servicio, _, _, _ = entorno
    monkeypatch.setattr("agentes.sistemas.sistema_service.RAIZ_PREDETERMINADA", "ejemplos/matricula_demo")
    servicio.project_root = Path(__file__).resolve().parents[4]
    servicio.sembrar_matricula()
    servicio.sembrar_matricula()  # no se duplica

    [sistema] = servicio.listar()
    assert sistema["nombre"] == "Matrícula Demo" and sistema["aparece_en_hu"] is True
    detalle = servicio.obtener(sistema["id"])
    assert {f["origen"] for lista in detalle["fuentes"].values() for f in lista} == {"codigo"}
    assert _fuente(detalle, "regla", "Maximo credito periodo")["texto"].endswith("Valor actual: 18.")
    assert _fuente(detalle, "glosario", "Estudiante")
    assert set(detalle["fuentes"]) == {"glosario", "regla"}  # sin módulos


def test_la_carga_hecha_a_mano_se_reemplaza_por_el_codigo_sin_tocar_lo_editado(entorno, monkeypatch):
    servicio, _, _, repositorio = entorno
    monkeypatch.setattr("agentes.sistemas.sistema_service.RAIZ_PREDETERMINADA", "ejemplos/matricula_demo")
    servicio.project_root = Path(__file__).resolve().parents[4]
    item = servicio.repositorio.insertar_sistema({"nombre": "Matrícula Demo", "repositorio_url": "https://github.com/org/m.git",
                                                  "rama": "main", "estado": "activo", "creado_por": "Carga inicial"})
    base = {"sistema_id": item["id"], "tipo": "glosario", "simbolo": None, "evidencia": "Glosario", "origen": "carga_inicial"}
    servicio.repositorio.insertar_fuente([
        {**base, "clave": "a mano", "titulo": "A mano", "texto": "Sin tocar."},
        {**base, "clave": "editado", "titulo": "Editado", "texto": "La persona lo cambió."},
        {**base, "clave": "estudiante", "titulo": "Estudiante", "texto": "Eliminado por la persona.", "estado": "eliminada"},
    ])
    editado = next(f for f in servicio.repositorio.listar_fuente(item["id"]) if f["clave"] == "editado")
    servicio.editar_fuente(item["id"], editado["id"], "Editado", "La persona lo cambió.", None)

    servicio.sembrar_matricula()  # al arrancar

    detalle = servicio.obtener(item["id"])
    titulo = {f["titulo"]: f["origen"] for f in detalle["fuentes"]["glosario"]}
    assert "A mano" not in titulo  # la carga a mano sin tocar se reemplaza por el código
    assert titulo["Editado"] == "manual"  # lo editado se queda
    assert "Estudiante" not in titulo  # lo eliminado no vuelve
    assert titulo["Profesor"] == "codigo"
    servicio.sembrar_matricula()
    assert servicio.obtener(item["id"])["resumen"] == detalle["resumen"]  # una sola vez


def test_una_base_del_flujo_anterior_queda_vigente_y_activa(entorno):
    from sqlalchemy import update as actualizar

    from agentes.sistemas.repositorio_sistema import fuente_sistema, sistema

    servicio, _, _, repositorio = entorno
    detalle = servicio.registrar({"nombre": "Viejo", "repositorio_url": "https://github.com/org/v.git"}, None)
    lista = servicio.repositorio.listar_fuente(detalle["id"])
    with repositorio.motor.begin() as conexion:
        conexion.execute(actualizar(sistema).values(estado="borrador"))
        conexion.execute(actualizar(fuente_sistema).where(fuente_sistema.c.id == lista[0]["id"]).values(estado="por_revisar"))
        conexion.execute(actualizar(fuente_sistema).where(fuente_sistema.c.id == lista[1]["id"]).values(estado="descartada"))
    RepositorioSistema(repositorio.motor)  # al arrancar se convierte
    convertido = servicio.obtener(detalle["id"])
    assert convertido["estado"] == "activo"
    assert sum(len(x) for x in convertido["fuentes"].values()) == len(lista) - 1


# --- API -------------------------------------------------------------------------------------------
def test_editar_y_eliminar_un_sistema_sin_hu(entorno):
    servicio, _, _, _ = entorno
    creado = servicio.registrar({"nombre": "Biblioteca Demo", "repositorio_url": "https://github.com/org/b.git"}, None)
    sistema_id = creado["id"]
    assert creado["hu"] == {"total": 0, "historias": 0, "aprobada": 0, "en_proceso": 0}

    # Solo datos: no vuelve a leer el código.
    editado = servicio.actualizar(sistema_id, {"nombre": "Biblioteca", "descripcion": "Préstamos",
                                               "repositorio_url": "https://github.com/org/b.git", "rama": "main"}, None)
    assert editado["nombre"] == "Biblioteca" and editado["descripcion"] == "Préstamos" and "revision" not in editado
    # Otra rama: lee el código de una vez.
    assert "revision" in servicio.actualizar(sistema_id, {"nombre": "Biblioteca", "repositorio_url": "https://github.com/org/b.git",
                                                          "rama": "desarrollo"}, None)
    with pytest.raises(SistemaError, match="credenciales"):
        servicio.actualizar(sistema_id, {"nombre": "Biblioteca", "repositorio_url": "https://u:secreto@github.com/org/b.git"}, None)

    servicio.eliminar(sistema_id, None)
    assert servicio.listar() == [] and servicio.repositorio.listar_fuente(sistema_id) == []
    with pytest.raises(SistemaError):
        servicio.obtener(sistema_id)


def test_un_sistema_con_hu_no_se_elimina_ni_cambia_de_nombre(entorno):
    servicio, _, _, repositorio = entorno
    creado = servicio.registrar({"nombre": "Biblioteca Demo", "repositorio_url": "https://github.com/org/b.git"}, None)
    repositorio.guardar_historia("11111111-1111-1111-1111-111111111111", {"system": "biblioteca demo", "status": "aprobada"})

    assert servicio.obtener(creado["id"])["hu"]["total"] == 1
    with pytest.raises(SistemaError, match="Elimínelas primero"):
        servicio.eliminar(creado["id"], None)
    with pytest.raises(SistemaError, match="no se puede cambiar"):
        servicio.actualizar(creado["id"], {"nombre": "Otro nombre", "repositorio_url": "https://github.com/org/b.git"}, None)
    # La descripción sí se puede cambiar.
    assert servicio.actualizar(creado["id"], {"nombre": "Biblioteca Demo", "descripcion": "Nueva",
                                             "repositorio_url": "https://github.com/org/b.git"}, None)["descripcion"] == "Nueva"

    repositorio.eliminar_historia("11111111-1111-1111-1111-111111111111")
    servicio.eliminar(creado["id"], None)
    assert servicio.listar() == []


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


def test_api_registra_y_permite_agregar_editar_y_eliminar_fuentes(api):
    cliente, _ = api
    base = "/api/analista/sistemas"
    assert cliente.post(base, json={"nombre": "X", "repositorio_url": "https://github.com/org/x.git"}).status_code == 422

    creado = cliente.post(base, json={"nombre": "Biblioteca Demo", "repositorio_url": "https://github.com/org/b.git"})
    assert creado.status_code == 201, creado.text
    sistema_id = creado.json()["id"]
    assert [s["nombre"] for s in cliente.get(f"{base}/activos").json()["sistemas"]] == ["Biblioteca Demo"]

    nuevo = cliente.post(f"{base}/{sistema_id}/fuentes", json={"tipo": "glosario", "titulo": "Préstamo", "texto": "Libro entregado a una persona."})
    assert nuevo.status_code == 201 and nuevo.json()["origen"] == "manual"
    fuente_id = nuevo.json()["id"]
    editado = cliente.put(f"{base}/{sistema_id}/fuentes/{fuente_id}", json={"titulo": "Préstamo", "texto": "Libro prestado."})
    assert editado.status_code == 200 and editado.json()["texto"] == "Libro prestado."
    assert cliente.delete(f"{base}/{sistema_id}/fuentes/{fuente_id}").status_code == 204
    assert cliente.delete(f"{base}/{sistema_id}/fuentes/{fuente_id}").status_code == 404
    assert cliente.post(f"{base}/{sistema_id}/fuentes", json={"tipo": "otro", "titulo": "Aa", "texto": "Bbb"}).status_code == 422
    assert cliente.get(f"{base}/00000000-0000-0000-0000-000000000000").status_code == 404

    cambio = cliente.put(f"{base}/{sistema_id}", json={"nombre": "Biblioteca", "descripcion": "Préstamos",
                                                       "repositorio_url": "https://github.com/org/b.git", "rama": "main"})
    assert cambio.status_code == 200 and cambio.json()["nombre"] == "Biblioteca"
    assert cliente.delete(f"{base}/{sistema_id}").status_code == 204
    assert cliente.delete(f"{base}/{sistema_id}").status_code == 404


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
    assert cliente.delete("/api/analista/sistemas/00000000-0000-0000-0000-000000000000").status_code == 403


def test_la_revision_es_automatica_cada_15_dias_para_todos_los_sistemas(entorno, monkeypatch):
    """Al crear se lee el código; después se revisa solo cuando cumple SISTEMA_REVISION_DIAS (nadie pulsa un botón)."""
    from datetime import UTC, datetime, timedelta

    from agentes.sistemas.sistema_service import proxima_revision, revision_pendiente

    servicio, _raiz, estado, _ = entorno
    detalle = servicio.registrar({"nombre": "Auto", "repositorio_url": "https://github.com/org/auto.git"}, None)
    assert detalle["revisado_en"] and detalle["revision_dia"] == 15  # leído al crearlo
    marca = servicio.project_root / "repositorio_sistema" / detalle["id"] / ".origen-repositorio.json"
    marca.parent.mkdir(parents=True, exist_ok=True)
    marca.write_text("{}", encoding="utf-8")

    llamada = []
    original = servicio._sincronizador
    servicio._sincronizador = lambda *args: (llamada.append(args), original(*args))[1]
    assert servicio.preparar_codigo_de_todos()[detalle["id"]] == "vigente"  # aún no toca: no descarga
    assert llamada == []

    hace_16_dias = (datetime.now(UTC) - timedelta(days=16)).isoformat()
    servicio.repositorio.actualizar_sistema(detalle["id"], revisado_en=hace_16_dias)
    assert servicio.preparar_codigo_de_todos()[detalle["id"]] == "regenerado"
    assert len(llamada) == 1
    assert not revision_pendiente(servicio.repositorio.obtener_sistema(detalle["id"])["revisado_en"])

    # Con la variable se revisa antes: cada 7 días.
    monkeypatch.setenv("SISTEMA_REVISION_DIAS", "7")
    hace_8_dias = (datetime.now(UTC) - timedelta(days=8)).isoformat()
    assert revision_pendiente(hace_8_dias)
    assert proxima_revision("2026-12-02T10:00:00+00:00").startswith("2026-12-09")

    # Si falta la copia (redespliegue) y no toca revisar, solo se descarga.
    marca.unlink()
    llamada.clear()
    assert servicio.asegurar_codigo(detalle["id"]) == "descargado"
    assert len(llamada) == 1

    estado["falla"] = True
    servicio.repositorio.actualizar_sistema(detalle["id"], revisado_en=hace_16_dias)
    assert servicio.asegurar_codigo(detalle["id"]) == "no_disponible"  # sin código, la HU sigue
    assert servicio.asegurar_codigo("no-existe") == "no_disponible"


def test_un_repositorio_sin_acceso_queda_avisado_en_sistemas_y_en_observabilidad(entorno):
    from agentes.conocimiento.repositorio_codigo import RepositorioSinAccesoError
    from agentes.metricas.observabilidad_service import ObservabilidadService

    servicio, _raiz, estado, _ = entorno
    original = servicio._sincronizador

    def sin_acceso(*_args):
        raise RepositorioSinAccesoError("Sin acceso al repositorio: parece privado y falta la credencial de Azure DevOps.")

    servicio._sincronizador = sin_acceso
    detalle = servicio.registrar({"nombre": "Restaurante",
                                  "repositorio_url": "https://org@dev.azure.com/org/proyecto/_git/restaurante"}, None)
    assert detalle["repositorio_url"] == "https://dev.azure.com/org/proyecto/_git/restaurante"  # sin el usuario
    assert detalle["aviso_codigo"] == "Sin acceso al repositorio: parece privado y falta la credencial de Azure DevOps."
    assert detalle["revision"]["aviso"] == detalle["aviso_codigo"]
    assert servicio.sistema_sin_codigo() == [{"nombre": "Restaurante", "aviso": detalle["aviso_codigo"]}]

    alerta = ObservabilidadService(None, None, sistema_sin_codigo=servicio.sistema_sin_codigo)._alerta_codigo()
    assert alerta[0]["titulo"] == "1 sistema(s) sin acceso a su código"
    assert "Restaurante" in alerta[0]["detalle"]

    # Con la credencial ya configurada, la siguiente revisión lo lee y el aviso desaparece solo.
    servicio._sincronizador = original
    servicio.repositorio.actualizar_sistema(detalle["id"], revisado_en=None)
    assert servicio.asegurar_codigo(detalle["id"]) == "regenerado"
    assert servicio.obtener(detalle["id"])["aviso_codigo"] is None
    assert servicio.sistema_sin_codigo() == []
