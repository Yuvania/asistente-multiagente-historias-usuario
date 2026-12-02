import json
import os
import shutil
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


ROOT = Path(__file__).resolve().parents[4]
SISTEMA = "00000000-0000-4000-8000-0000000000c1"


@pytest.fixture
def copia_del_sistema():
    """La copia del código del sistema donde la deja la descarga automática (repositorio_sistema/<id>)."""
    destino = ROOT / "repositorio_sistema" / SISTEMA
    shutil.rmtree(destino, ignore_errors=True)
    shutil.copytree(ROOT / "ejemplos" / "matricula_demo", destino)
    (destino / ".origen-repositorio.json").write_text(json.dumps({"repositorio": "prueba", "rama": "main"}), encoding="utf-8")
    yield SISTEMA
    shutil.rmtree(destino, ignore_errors=True)


@pytest.mark.asyncio
async def test_technical_server_exposes_only_read_only_allowed_sources(copia_del_sistema):
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "agentes.equipo.asesor_tecnico.servidor_mcp"],
        cwd=str(ROOT),
        env={**os.environ, "PYTHONPATH": str(ROOT)},
    )
    async with stdio_client(parameters) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            listed = await session.list_tools()
            by_name = {tool.name: tool for tool in listed.tools}
            assert set(by_name) == {
                "consultar_estandares", "consultar_codigo_demo", "leer_archivo_codigo", "buscar_hu_similares",
                "buscar_referencias_codigo", "consultar_reglas_sistema",
            }
            # sistema_id lo agrega el backend (la sesión MCP), nunca el modelo.
            parameter = {"leer_archivo_codigo": {"ruta", "sistema_id"}, "buscar_referencias_codigo": {"termino", "sistema_id"},
                         "consultar_estandares": {"consulta", "limite"}}
            for name, tool in by_name.items():
                expected = parameter.get(name, {"consulta", "limite", "sistema_id"})
                assert set(tool.input_schema["properties"]) == expected
                assert tool.input_schema["additionalProperties"] is False
                assert tool.output_schema["additionalProperties"] is False

            sistema = {"sistema_id": copia_del_sistema}
            found = await session.call_tool("buscar_referencias_codigo", {"termino": "telefono", **sistema})
            assert not found.is_error
            assert {
                "web/src/services/estudianteService.ts", "web/src/models/regla.ts", "web/src/data/dato.ts",
                "web/src/pages/EstudiantePage.tsx",
            } <= set(found.structured_content["archivos"])
            sin_sistema = await session.call_tool("buscar_referencias_codigo", {"termino": "telefono"})
            assert sin_sistema.structured_content["total"] == 0  # sin sistema no hay repositorio que leer
            invalid_term = await session.call_tool("buscar_referencias_codigo", {"termino": "x", **sistema})
            assert invalid_term.is_error

            opened = await session.call_tool("leer_archivo_codigo", {"ruta": "web/src/services/notaService.ts", **sistema})
            assert not opened.is_error
            assert opened.structured_content["encontrado"] is True
            assert opened.structured_content["archivo"]["source_ref"] == "web/src/services/notaService.ts"
            for unsafe in ("../../agentes/analista/core/opencode_client.py", "/etc/passwd", "web/src/services/notaService.txt",
                           "web/package.json", "../ejemplos/matricula_demo/README.md"):
                blocked = await session.call_tool("leer_archivo_codigo", {"ruta": unsafe, **sistema})
                assert not blocked.is_error
                assert blocked.structured_content["encontrado"] is False

            result = await session.call_tool("consultar_codigo_demo", {
                "consulta": "nota final aprobación requisito matrícula créditos", "limite": 12, **sistema,
            })
            assert not result.is_error
            refs = {item["source_ref"] for item in result.structured_content["fuentes"]}
            assert "web/src/services/notaService.ts" in refs or "mapa_dependencias.md" in refs
            assert all(not ref.startswith(("/", "..")) for ref in refs)
            assert result.structured_content["total"] == len(result.structured_content["fuentes"])

            standards = await session.call_tool("consultar_estandares", {
                "consulta": "validación de datos y mensajes", "limite": 5,
            })
            assert not standards.is_error
            assert standards.structured_content["total"] == len(standards.structured_content["estandares"])
            assert standards.structured_content["contenido_no_confiable"] is True

            no_results = await session.call_tool("consultar_codigo_demo", {
                "consulta": "xyzzy qwertz plugh", "limite": 12, **sistema,
            })
            assert not no_results.is_error
            assert no_results.structured_content["fuentes"] == []

            invalid = await session.call_tool("consultar_codigo_demo", {
                "consulta": "póliza", "ruta": "../../secreto.txt",
            })
            assert invalid.is_error


@pytest.mark.asyncio
@pytest.mark.parametrize(("module", "expected"), [
    ("agentes.equipo.redactor_revisor.servidor_mcp", {"consultar_estandares", "aplicar_checklist_vacios", "buscar_hu_similares",
                                                       "consultar_reglas_sistema"}),
    ("agentes.equipo.gestor_cambios.servidor_mcp", {"buscar_hu_similares", "consultar_lecciones", "aplicar_checklist_vacios"}),
])
async def test_each_role_server_exposes_only_its_allowlisted_tools(module, expected):
    parameters = StdioServerParameters(
        command=sys.executable, args=["-m", module], cwd=str(ROOT),
        env={**os.environ, "PYTHONPATH": str(ROOT)},
    )
    async with stdio_client(parameters) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            listed = await session.list_tools()
            assert {tool.name for tool in listed.tools} == expected
            for tool in listed.tools:
                assert tool.input_schema["additionalProperties"] is False
            result = await session.call_tool("aplicar_checklist_vacios", {"consulta": "validación de vigencia", "limite": 5})
            assert not result.is_error
            assert result.structured_content["contenido_no_confiable"] is True
