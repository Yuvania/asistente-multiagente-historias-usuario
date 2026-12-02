"""Hallazgo 6: aviso de HU duplicada en el Paso 2 (lo decide el backend; nunca bloquea)."""
from __future__ import annotations

import json

import pytest

from agentes.analista.core import hu_parecida
from agentes.analista.core.workflow_graph import WorkflowRuntime
from agentes.analista.core.workflow_models import FlowMode, WorkflowCreateRequest, WorkflowStage
from agentes.analista.tests.integration.test_workflow_analyst_writer import _analyst_response

HU_RETIRO = {
    "id": "8d0c2f0e-6a52-4b1f-9a55-3c8f1e7b2a10", "codigo": "HU-MAT-CUR-001", "titulo": "Retiro de curso",
    "requerimiento": "Permitir al estudiante retirar un curso matriculado antes de la fecha límite.",
    "historia": json.dumps({"asA": "estudiante", "iWant": "retirar un curso", "soThat": "no reprobarlo"}),
}
HU_TELEFONO = {
    "id": "1b6e9e44-2f0e-4c1c-8a0f-6a3f0b2c9d11", "codigo": "HU-MAT-EST-001", "titulo": "Actualizar teléfono",
    "requerimiento": "El estudiante actualiza su número de teléfono.", "historia": "{}",
}


def _vectorizador(lista_texto):
    """Vectores de juguete: el eje 0 es «retiro de curso», el eje 1 es «teléfono»."""
    return [[1.0, 0.1] if "retir" in texto.casefold() else [0.1, 1.0] for texto in lista_texto]


def test_encuentra_la_hu_aprobada_casi_igual():
    encontrada = hu_parecida.buscar_hu_parecida(
        "Que el estudiante pueda retirarse de un curso", [HU_TELEFONO, HU_RETIRO], vectorizador=_vectorizador,
    )
    assert encontrada["codigo"] == "HU-MAT-CUR-001" and encontrada["id"] == HU_RETIRO["id"]
    assert encontrada["similitud"] > 0.99


def test_no_avisa_si_ninguna_supera_el_umbral_ni_compara_con_la_misma_hu():
    assert hu_parecida.buscar_hu_parecida(
        "Reporte de notas por período", [HU_TELEFONO], vectorizador=lambda lista: [[1.0, 0.0], [0.0, 1.0]],
    ) is None
    assert hu_parecida.buscar_hu_parecida(
        "Retiro de curso", [HU_RETIRO], vectorizador=_vectorizador, excluir=[HU_RETIRO["id"]],
    ) is None


def test_sin_embeddings_no_avisa_y_el_flujo_sigue():
    def falla(_lista):
        raise TimeoutError("sin servicio")

    assert hu_parecida.buscar_hu_parecida("Retiro de curso", [HU_RETIRO], vectorizador=falla) is None


def test_el_umbral_se_configura(monkeypatch):
    monkeypatch.setenv("HU_PARECIDA_SIMILITUD_MINIMA", "0.9")
    assert hu_parecida.umbral() == 0.9
    monkeypatch.setenv("HU_PARECIDA_SIMILITUD_MINIMA", "alto")
    assert hu_parecida.umbral() == hu_parecida.UMBRAL_PREDETERMINADO


def test_el_texto_de_la_hu_incluye_titulo_requerimiento_y_quiero():
    texto = hu_parecida.texto_hu(HU_RETIRO)
    assert "Retiro de curso" in texto and "fecha límite" in texto and "Quiero retirar un curso" in texto


@pytest.mark.asyncio
async def test_el_paso_2_avisa_una_sola_vez_y_el_flujo_no_se_detiene():
    respuesta = [_analyst_response(ready=False, pending=True), _analyst_response(ready=True)]
    llamada = []

    async def analista(_state):
        return respuesta.pop(0)

    async def asesor(_state):
        return {"affected_modules": [], "dependencies": [], "risks": [], "critical_processes": [],
                "consulted_sources": [], "uncertainties": ["Prueba aislada."]}

    async def draft(_state):
        return {"como": "estudiante", "quiero": "retirar un curso", "para": "no reprobarlo",
                "criterios": [{"dado": "un curso matriculado", "cuando": "lo retiro", "entonces": "queda retirado"}]}

    async def review(_state):
        return {"requires_correction": False, "observations": []}

    def buscador(requerimiento, excluir):
        llamada.append((requerimiento, list(excluir)))
        return hu_parecida.buscar_hu_parecida(requerimiento, [HU_RETIRO], vectorizador=_vectorizador, excluir=excluir)

    runtime = WorkflowRuntime(analyst=analista, advisor=asesor, draft=draft, review=review,
                              buscador_hu_parecida=buscador)
    creado = await runtime.execute(WorkflowCreateRequest(
        mode=FlowMode.PRE_GROOMING, requirement="Que el estudiante pueda retirar un curso matriculado.",
    ))
    # El aviso llega con el análisis (Paso 2) y el flujo sigue a Negocio como siempre.
    assert creado.analyst_response.hu_parecida.codigo == "HU-MAT-CUR-001"
    assert creado.current_stage == WorkflowStage.BUSINESS_WAIT
    assert llamada[0][1] == [str(creado.workflow_id)]  # la propia HU nunca se compara consigo misma

    final = await runtime.resume(creado.workflow_id, {"answers": [{"question_id": "q-deadline", "answer": "Fin de mes."}]})
    # Se buscó una sola vez y el aviso se conserva en las rondas siguientes.
    assert len(llamada) == 1
    assert final.analyst_response.hu_parecida.codigo == "HU-MAT-CUR-001"
    assert final.current_stage == WorkflowStage.PO_APPROVAL
