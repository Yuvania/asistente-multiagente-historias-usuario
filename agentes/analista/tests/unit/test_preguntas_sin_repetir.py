"""Calidad de las preguntas a Negocio: cada tema llega una sola vez y la planificación no es una pregunta."""
from uuid import uuid4

import pytest

from agentes.analista.core import workflow_graph
from agentes.analista.core.models import QuestionCategory, QuestionState
from agentes.analista.core.output_parser import AgentOutput, AgentQuestionOutput
from agentes.analista.core.workflow_models import NotaHu
from agentes.equipo.analista import analista_service as orchestrator


def _respuesta(*, faltante, preguntas=(), planificacion=(), decision_tomada=()):
    output = AgentOutput(
        respuesta_markdown="Análisis.",
        analisis={"conocida": [], "faltante": list(faltante), "supuesta": [], "ambigua": []},
        preguntas=[AgentQuestionOutput(categoria=QuestionCategory.BUSINESS_RULES, pregunta=texto,
                                       estado=QuestionState.PENDING) for texto in preguntas],
        listo_para_redactor=False,
        planificacion=list(planificacion),
    )
    return orchestrator._to_response(
        output, conversation_id=uuid4(), request_id=uuid4(), turn_id=uuid4(), prior_questions=[],
        tool_executions=[], limitations=[], duration_ms=5, decision_tomada=decision_tomada,
    )


@pytest.fixture(autouse=True)
def _sin_similitud(monkeypatch):
    monkeypatch.setattr(orchestrator, "_similitud_vacio", lambda punto, referencia: None)
    monkeypatch.setattr(workflow_graph, "_similitud_decision", lambda punto, referencia: None)


# --- Planificación -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("texto", [
    "Fecha de entrega esperada del cambio",
    "¿Cuál es la fecha límite para la implementación?",
    "Prioridad de la HU frente a otros cambios",
    "Sprint en que se desarrolla",
    "Responsables del desarrollo",
])
def test_reconoce_la_planificacion(texto):
    assert orchestrator.es_planificacion(texto)


@pytest.mark.parametrize("texto", [
    "Fecha de entrega de la póliza al cliente",
    "Fecha de vencimiento de la póliza",
    "Estimación de la prima",
    "Prioridad del reclamo en la cola de atención",
])
def test_no_confunde_datos_del_negocio_con_planificacion(texto):
    assert not orchestrator.es_planificacion(texto)


def test_la_fecha_de_entrega_no_se_pregunta_ni_bloquea_y_queda_como_nota():
    response = _respuesta(faltante=["Fecha de entrega esperada del cambio"],
                          preguntas=["¿Cuál es la fecha límite para la implementación?"],
                          planificacion=["Negocio lo necesita antes del cierre de marzo"])
    assert response.preguntas == []
    assert response.analisis.faltante == []
    assert response.listo_para_redactor is True
    assert response.nota_planificacion == [
        "Negocio lo necesita antes del cierre de marzo",
        "¿Cuál es la fecha límite para la implementación?",
        "Fecha de entrega esperada del cambio",
    ]


def test_un_dato_del_negocio_parecido_si_se_pregunta():
    response = _respuesta(faltante=["Fecha de entrega de la póliza al cliente"])
    assert [item.pregunta for item in response.preguntas] == [
        "Falta definir: «Fecha de entrega de la póliza al cliente». ¿Cuál es la regla o el dato correcto?"]
    assert response.nota_planificacion == []


def test_la_planificacion_queda_como_nota_de_la_hu():
    assert NotaHu(tipo="planificacion", texto="Fecha de entrega: marzo").tipo == "planificacion"


# --- Decisiones del Asesor que Negocio ya tomó -------------------------------------------------------------
def test_un_vacio_parecido_a_una_decision_ya_tomada_no_se_vuelve_a_preguntar(monkeypatch):
    referencia_recibida = []

    def similitud(punto, referencia):
        referencia_recibida.extend(referencia)
        return [0.95 if "reporte mensual" in texto else 0.2 for texto in punto]

    monkeypatch.setattr(orchestrator, "_similitud_vacio", similitud)
    response = _respuesta(faltante=["Si el reporte mensual incluye la fecha", "Mensaje cuando no hay fecha"],
                          decision_tomada=["¿El reporte mensual también debe mostrar la fecha de vencimiento?"])
    assert "¿El reporte mensual también debe mostrar la fecha de vencimiento?" in referencia_recibida
    assert [item.pregunta for item in response.preguntas] == [
        "Falta definir: «Mensaje cuando no hay fecha». ¿Cuál es la regla o el dato correcto?"]
    assert response.supuesto_validar_po == ["Falta definir: Si el reporte mensual incluye la fecha"]


# --- El Asesor no repite lo que el Analista ya pregunta ------------------------------------------------------
def test_el_asesor_no_repite_una_pregunta_igual_del_analista():
    queda = workflow_graph._decision_sin_repetir(
        ["¿Aplica también a las pólizas colectivas?", "¿El aviso debe salir 30 días antes?",
         "¿EL AVISO DEBE SALIR 30 DÍAS ANTES"],
        ["¿Aplica también a las pólizas colectivas?"],
    )
    assert queda == ["¿El aviso debe salir 30 días antes?"]


def test_el_asesor_no_repite_una_pregunta_parecida_por_significado(monkeypatch):
    monkeypatch.setattr(workflow_graph, "_similitud_decision",
                        lambda punto, referencia: [0.93 if "colectivas" in texto else 0.4 for texto in punto])
    queda = workflow_graph._decision_sin_repetir(
        ["¿Las pólizas colectivas también muestran la fecha?", "¿Se muestra en el reporte mensual?"],
        ["¿El cambio aplica a las pólizas colectivas?"],
    )
    assert queda == ["¿Se muestra en el reporte mensual?"]


def test_sin_similitud_solo_se_quitan_las_iguales():
    queda = workflow_graph._decision_sin_repetir(["¿Las colectivas también?"], ["¿Aplica a las colectivas?"])
    assert queda == ["¿Las colectivas también?"]
