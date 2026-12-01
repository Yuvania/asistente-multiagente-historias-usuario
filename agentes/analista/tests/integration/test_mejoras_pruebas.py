"""Mejoras que salieron de las pruebas del 30 de noviembre (3 HU de Matrícula Demo con Azure OpenAI)."""
import pytest

from agentes.analista.core import workflow_graph
from agentes.analista.core.workflow_graph import WorkflowRuntime
from agentes.analista.core.workflow_models import FlowMode, WorkflowCreateRequest, WorkflowStage, WorkflowStatus

from agentes.analista.tests.integration.test_workflow_analyst_writer import _analyst_response

HISTORIA = {"como": "persona usuaria", "quiero": "registrar estudiantes sin teléfono", "para": "no perder registros",
            "criterios": [{"dado": "un estudiante", "cuando": "dejo el teléfono vacío", "entonces": "se guarda"}]}


@pytest.fixture(autouse=True)
def _sin_similitud(monkeypatch):
    monkeypatch.setattr(workflow_graph, "_similitud_decision", lambda punto, referencia: None)


# --- 3. Las decisiones del Asesor que repiten preguntas del Analista no llegan a Negocio ------------------------
ANALISTA = [
    "Si la persona escribe un teléfono, ¿qué mensaje debe mostrarse cuando no tenga exactamente 8 dígitos?",
    "Cuando el teléfono quede vacío, ¿el sistema debe permitir guardar sin mostrar ningún aviso, o debe advertir algo?",
    "¿Qué debe pasar con los estudiantes que ya tienen un teléfono guardado hoy?",
    "¿Quiénes pueden hacer este retiro: solo el estudiante, también Registro Académico u otro rol?",
]


@pytest.mark.parametrize("repetida", [
    "¿Cuál es el mensaje de error exacto que debe mostrarse si el teléfono es ingresado pero no tiene exactamente 8 dígitos?",
    "¿Se debe permitir guardar un registro con el teléfono vacío sin mostrar ningún aviso o advertencia?",
    "¿Qué se debe hacer con estudiantes que ya tienen teléfono guardado actualmente?",
    "Determinar el procedimiento y permisos para realizar un retiro: ¿solo el estudiante o también personal académico?",
])
def test_una_decision_con_las_mismas_palabras_se_descarta(repetida):
    assert workflow_graph._decision_sin_repetir([repetida], ANALISTA) == []


def test_una_decision_de_otro_tema_se_conserva():
    distinta = ("¿El teléfono opcional debe mostrarse siempre como campo visible con indicación de opcionalidad "
                "o la pantalla debe ocultarlo cuando está vacío?")
    assert workflow_graph._decision_sin_repetir([distinta], ANALISTA) == [distinta]


# --- 1, 2, 4 y 5: el Redactor-Revisor ---------------------------------------------------------------------------
async def _analista_listo(_state):
    return _analyst_response(ready=True)


async def _asesor(_state):
    return {"impacto_negocio": [{"area": "Notas", "hoy": "Aprueba con 70.", "debe": "Ampliación pendiente de definición."}],
            "affected_modules": [], "dependencies": [], "risks": [], "critical_processes": [], "consulted_sources": [],
            "uncertainties": ["Prueba aislada del Asesor Técnico."]}


@pytest.mark.asyncio
async def test_una_sola_ronda_y_sin_repetir_lo_ya_corregido():
    """Si la segunda revisión repite lo que ya se corrigió, no es un defecto nuevo: va al PO sin observaciones."""
    revision = [
        {"requires_correction": True, "observations": ["Falta indicar que se muestra «Sin teléfono» en el expediente"]},
        {"requires_correction": True, "observations": ["Falta indicar que se muestra «Sin teléfono» en el expediente."],
         "confianza": 0.98},
    ]
    redaccion = []

    async def draft(state):
        redaccion.append(state.get("review_observations", []))
        return HISTORIA

    async def review(_state):
        return revision.pop(0)

    runtime = WorkflowRuntime(analyst=_analista_listo, draft=draft, review=review, advisor=_asesor)
    result = await runtime.execute(WorkflowCreateRequest(mode=FlowMode.PRE_GROOMING, requirement="Teléfono opcional"))

    assert (result.current_stage, result.status) == (WorkflowStage.PO_APPROVAL, WorkflowStatus.INTERRUPTED)
    assert len(redaccion) == 2 and revision == []  # redactar, revisar, corregir una vez y revisar
    assert result.draft_story.review_status.value == "reviewed"
    assert result.ultima_revision == []
    assert result.completion_reason is None


@pytest.mark.asyncio
async def test_el_redactor_recibe_las_respuestas_y_actualiza_el_impacto():
    recibido = {}

    async def draft(state):
        recibido.update(workflow_graph_analisis(state))
        return {**HISTORIA, "impacto_actualizado": [
            {"area": "Notas", "hoy": "Aprueba con 70.", "debe": "Aprueba con 75; de 60 a 74 es Ampliación."}]}

    async def review(_state):
        return {"requires_correction": False, "observations": []}

    def workflow_graph_analisis(state):
        return {"clarificaciones": state.get("business_clarifications", []),
                "impacto": state.get("technical_assessment", {}).get("impacto_negocio", [])}

    runtime = WorkflowRuntime(analyst=_analista_listo, draft=draft, review=review, advisor=_asesor)
    result = await runtime.execute(WorkflowCreateRequest(mode=FlowMode.PRE_GROOMING, requirement="Nota 70 a 75"))

    assert recibido["impacto"][0]["debe"] == "Ampliación pendiente de definición."
    assert result.technical_assessment.impacto_negocio[0].debe == "Aprueba con 75; de 60 a 74 es Ampliación."
    assert "impacto_actualizado" not in result.draft_story.model_dump()


@pytest.mark.asyncio
async def test_el_redactor_recibe_cada_respuesta_de_negocio_tal_como_la_dio(monkeypatch):
    """La regla que Negocio respondió llega tal cual al Redactor, aunque el resumen del Analista no la repita."""
    recibido = {}

    class RedactorFalso:
        async def draft(self, *, analyst_response, **_datos):
            recibido.update(analyst_response)
            return HISTORIA

        async def review(self, **_datos):
            return {"requires_correction": False, "observations": []}

    monkeypatch.setattr(workflow_graph, "RedactorRevisorService", RedactorFalso)
    respuestas = [_analyst_response(ready=False, pending=True), _analyst_response(ready=True)]

    async def analista(_state):
        return respuestas.pop(0)

    runtime = WorkflowRuntime(analyst=analista, advisor=_asesor)
    created = await runtime.execute(WorkflowCreateRequest(mode=FlowMode.PRE_GROOMING, requirement="Retiro de curso"))
    interrupcion = runtime.pending_interrupt(created.workflow_id)
    pregunta = interrupcion["payload"]["questions"][0]
    await runtime.resume(created.workflow_id, {"answers": [
        {"question_id": pregunta["question_id"], "answer": "Sí puede rematricular si hay cupo y está en plazo."}]})

    assert recibido["respuestas_de_negocio"] == [
        {"pregunta": pregunta["pregunta"], "respuesta": "Sí puede rematricular si hay cupo y está en plazo."}]
    assert recibido["impacto_en_otros_modulos"][0]["area"] == "Notas"
