"""Escalado por baja confianza (lámina 48): el agente declina y explica, una persona decide y el caso queda registrado."""
from __future__ import annotations

from uuid import uuid4

import pytest

from agentes.analista.core.confianza import umbral_de
from agentes.analista.core.models import AgentTurnResponse, Analysis
from agentes.analista.core.workflow_graph import WorkflowRuntime
from agentes.analista.core.workflow_models import FlowMode, WorkflowCreateRequest, WorkflowStage, WorkflowStatus
from agentes.metricas.registro_consumo import (
    DecisionConfianzaPersona, EvaluacionConfianza, agregar_registrador_confianza, quitar_registrador_confianza,
)


def _analista(confianza: float | None, motivo: str = "No se confirmó el canal de consulta.") -> AgentTurnResponse:
    return AgentTurnResponse(
        conversation_id=uuid4(), request_id=uuid4(), turn_id=uuid4(), estado="completado",
        respuesta_markdown="Análisis.", analisis=Analysis(conocida=["Consultar saldos."], faltante=[], supuesta=[], ambigua=[]),
        preguntas=[], fuentes_consultadas=[], listo_para_redactor=True, limitaciones=[], duracion_ms=1,
        prompt_version="1.0.0", confianza=confianza, motivo_confianza=motivo if confianza is not None else None,
    )


def _asesor(confianza: float | None = None):
    async def asesor(_state):
        return {"affected_modules": [], "dependencies": [], "risks": [], "critical_processes": [],
                "consulted_sources": [], "uncertainties": ["Sin fuentes en la prueba."], "confianza": confianza,
                "motivo_confianza": "No encontré el módulo de saldos." if confianza is not None else None}
    return asesor


async def _redactar(_state):
    return {"como": "cliente", "quiero": "consultar mi saldo", "para": "conocer mi disponible",
            "criterios": [{"dado": "una cuenta activa", "cuando": "consulto", "entonces": "veo el saldo"}]}


def _revisar(confianza: float | None = None):
    async def revisar(_state):
        return {"requires_correction": False, "observations": [], "confianza": confianza,
                "motivo_confianza": "El plazo no quedó confirmado." if confianza is not None else None}
    return revisar


@pytest.fixture()
def registro():
    lista: list = []

    async def guardar(dato, contexto):
        lista.append((dato, contexto))

    agregar_registrador_confianza(guardar)
    yield lista
    quitar_registrador_confianza(guardar)


def _runtime(*, analista, asesor=None, revisar=None, llamadas=None):
    async def analyst(_state):
        if llamadas is not None:
            llamadas.append("analista")
        return analista.pop(0) if isinstance(analista, list) else analista

    return WorkflowRuntime(analyst=analyst, advisor=asesor or _asesor(), draft=_redactar, review=revisar or _revisar())


def test_cada_agente_tiene_su_umbral_y_se_puede_cambiar(monkeypatch):
    assert umbral_de("analista") == 0.8
    assert umbral_de("redactor_revisor") == 0.9
    monkeypatch.setenv("CONFIANZA_UMBRAL_ANALISTA", "0,95")
    assert umbral_de("analista") == 0.95


@pytest.mark.asyncio
async def test_confianza_alta_no_pausa_y_queda_registrada(registro):
    runtime = _runtime(analista=_analista(0.92))
    resultado = await runtime.execute(WorkflowCreateRequest(mode=FlowMode.PRE_GROOMING, requirement="Consultar saldos"))
    assert resultado.current_stage == WorkflowStage.PO_APPROVAL
    evaluacion = [dato for dato, _ in registro if isinstance(dato, EvaluacionConfianza)]
    assert [(item.agente, item.confianza, item.baja) for item in evaluacion] == [
        ("analista", 0.92, False), ("asesor_tecnico", None, False), ("redactor_revisor", None, False)]
    # El registro va con su flujo, para Observabilidad.
    assert registro[0][1].workflow_id == str(resultado.workflow_id)


@pytest.mark.asyncio
async def test_baja_confianza_antes_de_otro_agente_pausa_y_la_persona_continua(registro):
    runtime = _runtime(analista=_analista(0.5))
    pausa = await runtime.execute(WorkflowCreateRequest(mode=FlowMode.PRE_GROOMING, requirement="Consultar saldos"))
    assert (pausa.current_stage, pausa.status) == (WorkflowStage.CONFIDENCE_REVIEW, WorkflowStatus.INTERRUPTED)
    pendiente = runtime.pending_interrupt(pausa.workflow_id)["payload"]
    assert pendiente["kind"] == "baja_confianza"
    [alerta] = pendiente["alerta_confianza"]
    assert (alerta["nombre"], alerta["confianza"], alerta["umbral"]) == ("Agente Analista", 0.5, 0.8)
    assert alerta["motivo"] == "No se confirmó el canal de consulta."

    siguio = await runtime.resume(pausa.workflow_id, {"decision": "continuar"})
    # Continúa a donde iba (el Asesor y luego el Redactor-Revisor) hasta la aprobación del PO.
    assert siguio.current_stage == WorkflowStage.PO_APPROVAL
    assert runtime.pending_interrupt(pausa.workflow_id)["payload"]["alerta_confianza"] == []
    decision = [dato for dato, _ in registro if isinstance(dato, DecisionConfianzaPersona)]
    assert decision == [DecisionConfianzaPersona(agente="analista", decision="continuar")]


@pytest.mark.asyncio
async def test_la_persona_puede_repetir_el_paso_o_pasar_a_modo_manual(registro):
    llamadas: list[str] = []
    runtime = _runtime(analista=[_analista(0.4), _analista(0.95)], llamadas=llamadas)
    pausa = await runtime.execute(WorkflowCreateRequest(mode=FlowMode.PRE_GROOMING, requirement="Consultar saldos"))
    repetido = await runtime.resume(pausa.workflow_id, {"decision": "repetir"})
    assert llamadas == ["analista", "analista"]
    assert repetido.current_stage == WorkflowStage.PO_APPROVAL

    otro = _runtime(analista=_analista(0.3))
    pausa = await otro.execute(WorkflowCreateRequest(mode=FlowMode.PRE_GROOMING, requirement="Consultar saldos"))
    manual = await otro.resume(pausa.workflow_id, {"decision": "manual"})
    assert manual.status == WorkflowStatus.CANCELLED
    assert "modo manual" in manual.completion_reason and "Agente Analista" in manual.completion_reason
    assert manual.draft_story is None


@pytest.mark.asyncio
async def test_si_sigue_una_persona_no_hay_otra_pausa_y_ella_ve_la_alerta(registro):
    # El Redactor-Revisor con 0,85 (su umbral es 0,9): la alerta llega a la aprobación del PO.
    runtime = _runtime(analista=_analista(0.9), revisar=_revisar(0.85))
    resultado = await runtime.execute(WorkflowCreateRequest(mode=FlowMode.PRE_GROOMING, requirement="Consultar saldos"))
    assert resultado.current_stage == WorkflowStage.PO_APPROVAL
    [alerta] = runtime.pending_interrupt(resultado.workflow_id)["payload"]["alerta_confianza"]
    assert (alerta["agente"], alerta["pausa"]) == ("redactor_revisor", False)
    [evaluacion] = [dato for dato, _ in registro if isinstance(dato, EvaluacionConfianza) and dato.baja]
    assert evaluacion.decision == "en_decision_humana"
    # El PO devuelve: si el Redactor-Revisor vuelve a dudar, el PO lo ve otra vez en su nueva decisión.
    devuelto = await runtime.resume(resultado.workflow_id, {"decision": "devolver_redactor", "reason": "Confirmar plazo."})
    assert devuelto.current_stage == WorkflowStage.PO_APPROVAL
    assert runtime.pending_interrupt(resultado.workflow_id)["payload"]["alerta_confianza"] == [alerta]


@pytest.mark.asyncio
async def test_la_baja_confianza_del_asesor_tambien_pausa_antes_del_redactor(registro):
    runtime = _runtime(analista=_analista(0.95), asesor=_asesor(0.6))
    pausa = await runtime.execute(WorkflowCreateRequest(mode=FlowMode.PRE_GROOMING, requirement="Consultar saldos"))
    assert pausa.current_stage == WorkflowStage.CONFIDENCE_REVIEW
    assert runtime.pending_interrupt(pausa.workflow_id)["payload"]["alerta_confianza"][0]["nombre"] == "Asesor Técnico"
    siguio = await runtime.resume(pausa.workflow_id, {"decision": "continuar"})
    assert siguio.current_stage == WorkflowStage.PO_APPROVAL


@pytest.mark.asyncio
async def test_la_api_muestra_la_pausa_y_exige_que_decida_quien_lleva_la_historia(registro):
    from agentes.analista.api.errors import WorkflowApiError
    from agentes.analista.api.routes.workflows import (
        ConfianzaResume, _exigir_permiso_respuesta, _expected_interrupt_kind, _interrupt_response,
    )
    from agentes.seguridad.catalogo import ACCION

    runtime = _runtime(analista=_analista(0.5))
    pausa = await runtime.execute(WorkflowCreateRequest(mode=FlowMode.PRE_GROOMING, requirement="Consultar saldos"))
    publico = _interrupt_response(runtime, pausa.workflow_id)
    assert publico.kind == "baja_confianza" == _expected_interrupt_kind(runtime.get(pausa.workflow_id))
    assert publico.payload.alerta_confianza[0].nombre == "Agente Analista"
    cuerpo = ConfianzaResume(kind="baja_confianza", interrupt_id=publico.interrupt_id, response={"decision": "continuar"})
    with pytest.raises(WorkflowApiError):
        _exigir_permiso_respuesta(cuerpo, {"acciones": [ACCION.HISTORIA_VER]})
    _exigir_permiso_respuesta(cuerpo, {"acciones": [ACCION.HISTORIA_CREAR]})
