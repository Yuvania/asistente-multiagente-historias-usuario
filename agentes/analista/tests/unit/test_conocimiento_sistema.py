"""Lo que consultan los agentes de cada sistema: glosario, reglas y HU, siempre del sistema de la HU (corre también en SQL Server)."""
from __future__ import annotations

import asyncio

from agentes.analista.core.agent_registry import AgentId
from agentes.analista.core.ejecutor_mcp import SesionMCP
from agentes.analista.mcp import tools
from agentes.analista.memory.repositorio import RepositorioHU
from agentes.sistemas.conocimiento_sistema import ConocimientoSistemaService, establecer_conocimiento_sistema
from agentes.sistemas.contexto import con_sistema
from agentes.sistemas.repositorio_sistema import RepositorioSistema
from agentes.sistemas.sistema_service import SistemaService

HU = {
    "titulo": "Retiro de curso", "tipo_informacion": "HU", "requerimiento": "El estudiante puede retirar un curso",
    "historia": {"asA": "estudiante", "iWant": "retirar un curso matriculado", "soThat": "no reprobarlo"},
    "criterios": [], "aclaraciones": [{"pregunta": "¿Hasta cuándo?", "respuesta": "Hasta la semana 8"}],
}


class Vectorizador:
    """Embeddings de prueba: un número por palabra clave (cuenta las llamadas)."""

    clave = ("estudiante", "curso", "nota", "credito", "telefono")

    def __init__(self):
        self.textos: list[str] = []

    def __call__(self, lista: list[str]) -> list[list[float]]:
        self.textos.extend(lista)
        return [[float(palabra in texto.casefold()) + 0.01 for palabra in self.clave] for texto in lista]


def _entorno(tmp_path, vectorizador=None):
    repo_hu = RepositorioHU(tmp_path / "base.db")
    repositorio = RepositorioSistema(repo_hu.motor)
    servicio = SistemaService(repositorio, sincronizador=lambda *_: (_ for _ in ()).throw(OSError()))
    uno = repositorio.insertar_sistema({"nombre": "Uno", "repositorio_url": "https://github.com/o/uno.git"})
    dos = repositorio.insertar_sistema({"nombre": "Dos", "repositorio_url": "https://github.com/o/dos.git"})
    base = {"tipo": "glosario", "simbolo": None, "evidencia": "x", "origen": "codigo"}
    repositorio.insertar_fuente([
        {**base, "sistema_id": uno["id"], "clave": "estudiante", "titulo": "Estudiante", "texto": "Persona matriculada."},
        {**base, "sistema_id": uno["id"], "clave": "nota", "titulo": "Nota", "texto": "Calificación de un curso."},
        {**base, "sistema_id": dos["id"], "clave": "estudiante", "titulo": "Estudiante", "texto": "Del otro sistema."},
        {**base, "sistema_id": uno["id"], "tipo": "regla", "clave": "MAXIMO_CREDITO", "titulo": "Maximo credito",
         "texto": "Créditos por período. Valor actual: 18.", "valor": "18"},
    ])
    conocimiento = ConocimientoSistemaService(
        repositorio, lambda sistema_id, limite: repo_hu.listar_hu_para_comparar(limite, sistema_id),
        vectorizador_factory=lambda: vectorizador,
    )
    establecer_conocimiento_sistema(conocimiento)
    return repo_hu, repositorio, servicio, conocimiento, uno["id"], dos["id"]


def test_cada_sistema_ve_solo_su_glosario_y_sus_reglas(tmp_path):
    _, _, _, _, uno, dos = _entorno(tmp_path)
    resultado = tools.consultar_glosario("estudiante matriculado", 5, sistema_id=uno)
    assert [item.definicion for item in resultado.definiciones] == ["Persona matriculada."]
    assert tools.consultar_glosario("estudiante", 5, sistema_id=dos).definiciones[0].definicion == "Del otro sistema."
    regla = tools.consultar_reglas_sistema("créditos por período", 5, sistema_id=uno)
    assert regla.reglas[0].valor_en_codigo == "18" and regla.reglas[0].confirmado_por_persona is False
    sin = tools.consultar_glosario("estudiante", 5)
    assert sin.definiciones == [] and "no tiene un sistema" in sin.aviso


def test_lo_agregado_por_la_persona_se_usa_y_lo_eliminado_no(tmp_path):
    _, repositorio, servicio, _, uno, _ = _entorno(tmp_path)
    servicio.crear_fuente(uno, "glosario", "Beca", "Descuento en la matrícula de un estudiante.", None)
    estudiante = next(f for f in repositorio.listar_fuente(uno, "glosario") if f["clave"] == "estudiante")
    servicio.eliminar_fuente(uno, estudiante["id"], None)

    resultado = tools.consultar_glosario("beca del estudiante", 5, sistema_id=uno)
    termino = {item.termino: item for item in resultado.definiciones}
    assert termino["Beca"].confirmado_por_persona is True and termino["Beca"].fuente == "Confirmado por una persona"
    assert "Estudiante" not in termino


def test_los_embeddings_se_guardan_y_se_recalculan_solo_si_cambia_el_texto(tmp_path):
    vectorizador = Vectorizador()
    _, repositorio, servicio, conocimiento, uno, _ = _entorno(tmp_path, vectorizador)

    primero = conocimiento.buscar_fuente(uno, "glosario", "nota del curso", 5)
    assert primero.modo == "significado" and primero.lista[0]["titulo"] == "Nota"
    assert len(vectorizador.textos) == 3  # la consulta y los dos términos del sistema

    vectorizador.textos.clear()
    conocimiento.buscar_fuente(uno, "glosario", "nota del curso", 5)
    assert vectorizador.textos == ["nota del curso"]  # los términos ya tenían su embedding guardado

    nota = next(f for f in repositorio.listar_fuente(uno, "glosario") if f["clave"] == "nota")
    servicio.editar_fuente(uno, nota["id"], "Nota", "Calificación del teléfono.", None)
    vectorizador.textos.clear()
    conocimiento.buscar_fuente(uno, "glosario", "nota", 5)
    assert len(vectorizador.textos) == 2  # la consulta y solo el término editado


def test_las_hu_similares_son_solo_las_aprobadas_del_mismo_sistema(tmp_path):
    repo_hu, _, _, _, uno, dos = _entorno(tmp_path)
    repo_hu.guardar_hu({**HU, "id": "0b3f6f0e-52c8-4f0b-9c1e-6a1d2f3b4c11", "codigo": "HU-UNO-001", "sistema_id": uno})
    repo_hu.guardar_hu({**HU, "id": "0b3f6f0e-52c8-4f0b-9c1e-6a1d2f3b4c12", "codigo": "HU-DOS-001", "sistema_id": dos})

    resultado = tools.buscar_hu_similares("retirar un curso", 5, sistema_id=uno)
    assert [item.id for item in resultado.historias] == ["HU-UNO-001"]
    assert resultado.historias[0].aclaraciones == ["¿Hasta cuándo? → Hasta la semana 8"]
    nuevo = tools.buscar_hu_similares("retirar un curso", 5, sistema_id="0b3f6f0e-0000-4000-8000-000000000000")
    assert nuevo.historias == [] and nuevo.aviso  # sistema nuevo: sin HU de otros sistemas


def test_la_sesion_mcp_agrega_el_sistema_de_la_hu_y_el_agente_no_lo_elige(tmp_path):
    _, _, _, _, uno, _ = _entorno(tmp_path)

    async def consultar():
        with con_sistema(uno):
            async with SesionMCP(AgentId.ANALYST) as sesion:
                return await sesion.invocar("consultar_glosario", "estudiante")

    resultado = asyncio.run(consultar())
    assert resultado.estado == "ok"
    assert [item["definicion"] for item in resultado.datos["definiciones"]] == ["Persona matriculada."]
