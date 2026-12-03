"""Listado paginado de historias: filtros, página y resumen de cada fila."""
from __future__ import annotations

from agentes.historias.paginacion import FiltroHistoria, normalizar, paginar_historia


def _historia(numero: int, **extra):
    base = {
        "id": f"id-{numero}", "number": f"HU-MAT-EST-{numero:03d}", "title": f"Historia {numero}",
        "status": "aprobada", "system": "Matrícula Demo", "createdAt": "2026-11-20",
        "acceptanceCriteria": [{"given": "x"}], "repositorySynced": True,
    }
    return {**base, **extra}


def test_pagina_con_los_datos_del_paginador_y_solo_el_resumen():
    lista = [_historia(n) for n in range(1, 24)]
    resultado = paginar_historia(lista, filtro=FiltroHistoria(), pagina=3, cantidad=10)
    assert resultado["paginaInfo"] == {"paginaActual": 3, "cantidadPorPagina": 10, "cantidadPaginas": 3, "total": 23}
    assert [fila["number"] for fila in resultado["registros"]] == ["HU-MAT-EST-021", "HU-MAT-EST-022", "HU-MAT-EST-023"]
    fila = resultado["registros"][0]
    assert "acceptanceCriteria" not in fila  # solo lo que muestra la tabla y lo que piden sus acciones
    assert fila["documentos"] == {"firmada": False, "firmada_en": None, "adendas": 0, "otros": 0}
    assert fila["repositorySynced"] is True


def test_una_pagina_fuera_de_rango_devuelve_la_ultima_y_una_cantidad_rara_la_predeterminada():
    lista = [_historia(n) for n in range(1, 6)]
    resultado = paginar_historia(lista, filtro=FiltroHistoria(), pagina=99, cantidad=7)
    assert resultado["paginaInfo"]["paginaActual"] == 1
    assert resultado["paginaInfo"]["cantidadPorPagina"] == 10
    vacio = paginar_historia([], filtro=FiltroHistoria())
    assert vacio["paginaInfo"] == {"paginaActual": 1, "cantidadPorPagina": 10, "cantidadPaginas": 1, "total": 0}


def test_filtros_por_codigo_titulo_sistema_y_anio_sin_tildes_ni_mayusculas():
    lista = [
        _historia(1, title="Teléfono opcional", system="Matrícula Demo"),
        _historia(2, title="Retiro de curso", system="Biblioteca Demo", createdAt="2025-03-01"),
        _historia(3, title="Nota mínima", system="Matrícula Demo"),
    ]
    assert [f["id"] for f in paginar_historia(lista, filtro=FiltroHistoria(titulo="TELEFONO"))["registros"]] == ["id-1"]
    assert [f["id"] for f in paginar_historia(lista, filtro=FiltroHistoria(codigo="est-002"))["registros"]] == ["id-2"]
    assert [f["id"] for f in paginar_historia(lista, filtro=FiltroHistoria(sistema="matricula demo"))["registros"]] == ["id-1", "id-3"]
    assert [f["id"] for f in paginar_historia(lista, filtro=FiltroHistoria(anio=2025))["registros"]] == ["id-2"]
    assert paginar_historia(lista, filtro=FiltroHistoria())["listaAnio"] == [2026, 2025]


def test_el_estado_firmada_y_el_filtro_de_documentos_salen_de_los_documentos():
    lista = [_historia(1), _historia(2), _historia(3, status="borrador")]
    resumen = {"id-1": {"firmada": True, "firmada_en": "2026-11-30", "adendas": 1, "otros": 0},
               "id-3": {"firmada": False, "firmada_en": None, "adendas": 0, "otros": 2}}
    firmada = paginar_historia(lista, filtro=FiltroHistoria(estado="firmada"), resumen_documento=resumen)
    assert [f["id"] for f in firmada["registros"]] == ["id-1"]
    aprobada = paginar_historia(lista, filtro=FiltroHistoria(estado="aprobada"), resumen_documento=resumen)
    assert [f["id"] for f in aprobada["registros"]] == ["id-2"]  # la firmada ya no cuenta como «aprobada»
    # La adenda no es un estado: la HU sigue «firmada» y se busca con el filtro de documentos.
    adenda = paginar_historia(lista, filtro=FiltroHistoria(documento="con_adenda"), resumen_documento=resumen)
    assert [f["id"] for f in adenda["registros"]] == ["id-1"]
    otro = paginar_historia(lista, filtro=FiltroHistoria(documento="con_otro"), resumen_documento=resumen)
    assert [f["id"] for f in otro["registros"]] == ["id-3"]
    firmada_con_adenda = paginar_historia(lista, filtro=FiltroHistoria(estado="firmada", documento="con_adenda"),
                                          resumen_documento=resumen)
    assert [f["id"] for f in firmada_con_adenda["registros"]] == ["id-1"]


def test_normalizar_quita_tildes_mayusculas_y_espacios():
    assert normalizar("  Matrícula   Demo ") == "matricula demo"


def test_la_ruta_devuelve_una_pagina_con_filtros(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from agentes.analista.api import errors
    from agentes.analista.api.routes import historias
    from agentes.analista.memory.repositorio import RepositorioHU

    app = FastAPI()
    errors.install_error_handlers(app)
    app.include_router(historias.router, prefix="/api/analista")
    app.state.repositorio = RepositorioHU(tmp_path / "repo.db")
    for numero in range(1, 13):
        historia = _historia(numero, id=f"0b3f6f0e-52c8-4f0b-9c1e-6a1d2f3b4c{numero:02d}", status="borrador")
        app.state.repositorio.guardar_historia(historia["id"], historia)
    cliente = TestClient(app)
    respuesta = cliente.get("/api/analista/historias/pagina", params={"pagina": 2, "cantidad": 10})
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["paginaInfo"]["total"] == 12 and len(cuerpo["registros"]) == 2
    filtrada = cliente.get("/api/analista/historias/pagina", params={"codigo": "EST-012"}).json()
    assert [fila["number"] for fila in filtrada["registros"]] == ["HU-MAT-EST-012"]
    assert cliente.get("/api/analista/historias/pagina", params={"cantidad": 500}).status_code == 422
