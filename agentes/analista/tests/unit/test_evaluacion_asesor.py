"""Escenarios de docs/evaluacion-asesor-tecnico.md: la evidencia de impacto debe ser alcanzable por MCP.

Se verifica la parte determinista: con los términos del escenario, la herramienta
buscar_referencias_codigo encuentra todos los archivos que el Asesor debería reportar.
"""
from __future__ import annotations

import pytest

from agentes.analista.mcp.technical_tools import buscar_referencias_codigo

RAIZ = "ejemplos/matricula_demo/"

ESCENARIO = {
    "telefono_opcional": (
        ("telefono", "DIGITO_TELEFONO", "formatearTelefono"),
        {"web/src/services/estudianteService.ts", "web/src/models/regla.ts", "web/src/models/modelo.ts",
         "web/src/pages/EstudiantePage.tsx", "web/src/data/dato.ts"},
    ),
    "nota_aprobacion_75": (
        ("NOTA_APROBACION", "estadoNota"),
        {"web/src/models/regla.ts", "web/src/services/notaService.ts", "web/src/pages/NotaPage.tsx",
         "web/src/services/matriculaService.ts", "web/src/services/expedienteService.ts"},
    ),
    "retiro_de_curso": (
        ("matriculado", "matriculaActual"),
        {"web/src/data/dato.ts", "web/src/services/matriculaService.ts", "web/src/services/catalogoService.ts",
         "web/src/pages/MatriculaPage.tsx", "web/src/pages/NotaPage.tsx", "web/src/services/expedienteService.ts"},
    ),
}


@pytest.mark.parametrize("nombre", sorted(ESCENARIO))
def test_reference_search_reaches_every_expected_module(nombre, sistema_demo):
    lista_termino, esperado = ESCENARIO[nombre]
    encontrado: set[str] = set()
    for termino in lista_termino:
        resultado = buscar_referencias_codigo(termino, sistema_id=sistema_demo)
        assert all(ref.contenido_no_confiable for ref in resultado.coincidencias)
        encontrado |= {archivo.removeprefix(RAIZ) for archivo in resultado.archivos}
    assert esperado <= encontrado, f"faltan: {sorted(esperado - encontrado)}"


def test_approval_trap_is_only_visible_by_following_the_state_function(sistema_demo):
    por_constante = {a.removeprefix(RAIZ) for a in buscar_referencias_codigo("NOTA_APROBACION", sistema_demo).archivos}
    por_funcion = {a.removeprefix(RAIZ) for a in buscar_referencias_codigo("estadoNota", sistema_demo).archivos}

    assert "web/src/services/matriculaService.ts" not in por_constante
    assert "web/src/services/matriculaService.ts" in por_funcion


def test_reference_search_returns_line_numbers_and_is_case_insensitive(sistema_demo):
    resultado = buscar_referencias_codigo("TELEFONO", sistema_demo)
    lineas = {(ref.source_ref.removeprefix(RAIZ), ref.linea) for ref in resultado.coincidencias}

    assert any(archivo == "web/src/services/estudianteService.ts" for archivo, _ in lineas)
    assert all(linea >= 1 for _, linea in lineas)
    assert resultado.total >= len(resultado.coincidencias)


def test_without_a_system_there_is_no_code_to_read():
    """Sin sistema (o con uno sin copia de su código) no se lee ningún repositorio fijo."""
    resultado = buscar_referencias_codigo("telefono")
    assert resultado.total == 0 and resultado.aviso
    assert buscar_referencias_codigo("telefono", "11111111-1111-1111-1111-111111111111").total == 0
