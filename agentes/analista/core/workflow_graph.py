"""LangGraph workflow with Analyst business interrupts and a bounded writer loop."""
from __future__ import annotations

import asyncio
import dataclasses
import functools
import inspect
import json
import logging
import os
import re
from collections.abc import Awaitable, Callable, Iterable, Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.types import Command, interrupt

from agentes.analista.core.agent_registry import AgentId
from agentes.analista.core.flujo import FIN, Paso, Ruta, construir_flujo
from agentes.equipo.gestor_cambios.gestor_cambios_service import GestorCambiosService
from agentes.analista.core.conversation_store import ConversationStore, StoreError
from agentes.analista.core.models import AgentTurnResponse, HuParecida, SendMessageRequest, QuestionState
from agentes.analista.core.hu_parecida import buscador_desde_repositorio
from agentes.metricas.registro_consumo import MODO_CAMBIO, MODO_CREACION, contexto_consumo
from agentes.analista.core.reintento import con_reintento
from agentes.analista.core.confianza import (
    ConfianzaDecisionSubmission, DecisionConfianza, evaluar as evaluar_confianza, registrar_decision,
    reemplazar_alerta,
)
from agentes.analista.core.aviso_fallo import TIPO_AVISO_FALLO, agente_del_error, detalle_fallo, es_fallo_de_agente
from agentes.analista.core.observability import Observability
from agentes.conocimiento.similitud import similitud_maxima
from agentes.analista.core.prompt_loader import load_prompt
from agentes.sistemas.contexto import con_sistema
from agentes.equipo.redactor_revisor.redactor_revisor_service import RedactorRevisorService
from agentes.equipo.asesor_tecnico.asesor_tecnico_service import AsesorTecnicoService
from agentes.analista.core import dato_sensible
from agentes.seguridad.bitacora_evento import EVENTO_DATO_SENSIBLE, anotar_evento
from agentes.analista.core.workflow_models import (
    AlcanceDecision,
    AlcanceDecisionSubmission,
    BusinessAnswerSubmission,
    ChangeDecision,
    ChangeDecisionSubmission,
    ChangePersistenceResult,
    ChangeRecommendation,
    DevolucionPO,
    DraftStory,
    FlowMode,
    NotaHu,
    PersistenceResult,
    POApprovalDecision,
    POApprovalSubmission,
    StoryDraftContent,
    StoryReviewOutput,
    TechnicalAssessment,
    WorkflowCreateRequest,
    WorkflowSnapshot,
    WorkflowStage,
    WorkflowState,
    WorkflowStatus,
    ReviewStatus,
)

logger = logging.getLogger(__name__)
# Aviso a quien creó la historia cuando los agentes terminan en segundo plano y nadie estaba mirando.
TIPO_AVISO_LISTA = "lista"

AnalystNode = Callable[[WorkflowState], Awaitable[AgentTurnResponse | Mapping[str, Any]]]
DraftNode = Callable[[WorkflowState], Awaitable[StoryDraftContent | Mapping[str, Any]]]
ReviewNode = Callable[[WorkflowState], Awaitable[StoryReviewOutput | Mapping[str, Any]]]
TechnicalAdvisorNode = Callable[[WorkflowState], Awaitable[TechnicalAssessment | Mapping[str, Any]]]
ChangeManagerNode = Callable[[WorkflowState, Any], Awaitable[ChangeRecommendation | Mapping[str, Any]]]


class WorkflowNotFoundError(LookupError):
    """The workflow has no checkpoint in this process."""


def _siguiente_del_analista(state: Mapping[str, Any]) -> str:
    if state.get("current_stage") == WorkflowStage.OUT_OF_SCOPE:
        return "alcance"
    pendiente = bool(state.get("pending_questions"))
    listo = bool(state.get("analyst_ready"))
    if (pendiente or listo) and not state.get("asesor_ejecutado"):
        return "asesor"
    if pendiente or state.get("decisiones_pendientes"):
        return "negocio"
    return "redactor" if listo else "vacios"


def _ronda_de_negocio(state: Mapping[str, Any]) -> int:
    """Número de la ronda de preguntas a Negocio: cada turno del Analista que preguntó es una ronda."""
    lista = (state.get("analyst_response") or {}).get("preguntas", [])
    return max(1, len({item.get("created_turn_id") for item in lista if item.get("created_turn_id")}))


def _siguiente_del_asesor(state: Mapping[str, Any]) -> str:
    if state.get("pending_questions") or state.get("decisiones_pendientes"):
        return "negocio"
    return "redactor" if state.get("analyst_ready") else "vacios"


def _hoy() -> str:
    return datetime.now(UTC).date().isoformat()


def _sin_que_inicial(texto: str) -> str:
    return re.sub(r"^\s*que\s+", "", texto, flags=re.IGNORECASE).strip() or texto


# Decisiones del Asesor que repiten una pregunta del Analista: se descartan si se parecen por significado.
# El Redactor-Revisor corrige su historia como máximo una vez; lo que quede lo ve el Product Owner.
MAXIMO_RONDA_CORRECCION = 1
# Calibrado para los embeddings de Azure OpenAI (text-embedding-3-small): dos preguntas con otras palabras sobre el
# mismo tema quedan entre 0,8 y 0,9. El 0,9 de antes era para el modelo anterior y no descartaba casi nada.
UMBRAL_SIMILITUD_DECISION = float(os.environ.get("ASESOR_UMBRAL_SIMILITUD_DECISION", "0.8"))
# Proporción de palabras con contenido compartidas (sobre el texto más corto) a partir de la cual dos textos tratan
# el mismo tema. Calibrado con las preguntas reales de las pruebas del 30 de noviembre: los repetidos quedan en 0,5 o
# más y los temas distintos, en 0,4 o menos.
UMBRAL_PALABRA_COMUN = 0.5

_PALABRA_VACIA = frozenset("""
    a al algo algun alguna alguno ante con cual cuales cuando de debe deben debera del desde donde el ella en entre es
    esta este esto estos hay la las lo los mas mismo misma no o otra otras otro otros para pero por que se si sin sobre
    solo su sus tambien tras un una uno y ya cada como hacer hoy puede pueden ser sea quedar queda
""".split())


def _clave_texto(texto: str) -> str:
    return " ".join(texto.casefold().split()).strip("¿¡.,;:!? ")


def _palabra_clave(texto: str) -> set[str]:
    """Raíces de las palabras con contenido: sin tildes, sin palabras vacías y sin plurales."""
    import unicodedata

    plano = "".join(c for c in unicodedata.normalize("NFKD", texto.casefold()) if not unicodedata.combining(c))
    raiz: set[str] = set()
    for palabra in re.findall(r"[a-z0-9]+", plano):
        if palabra in _PALABRA_VACIA or (len(palabra) < 3 and not palabra.isdigit()):
            continue
        if len(palabra) > 4:
            palabra = re.sub(r"(es|s)$", "", palabra)
        raiz.add(palabra[:6])
    return raiz


def _mismo_tema_por_palabra(texto: str, lista_referencia: list[str]) -> bool:
    propia = _palabra_clave(texto)
    if not propia:
        return False
    for referencia in lista_referencia:
        otra = _palabra_clave(referencia)
        comun = propia & otra
        # Al menos dos palabras en común: con textos muy cortos, una sola coincidencia no basta.
        if len(comun) >= 2 and len(comun) / min(len(propia), len(otra)) >= UMBRAL_PALABRA_COMUN:
            return True
    return False


def _similitud_decision(lista_punto: list[str], lista_referencia: list[str]) -> list[float] | None:
    """Costura de pruebas: similitud por significado (una llamada a los embeddings de Azure OpenAI)."""
    return similitud_maxima(lista_punto, lista_referencia)


def _decision_sin_repetir(lista_decision: list[str], lista_referencia: list[str]) -> list[str]:
    """Quita las decisiones del Asesor que Negocio ya ve como pregunta del Analista o que ya respondió.

    Primero por texto igual, después por palabras en común y por último por significado. Si la similitud no está
    disponible, se quitan solo las iguales y las de mismas palabras: es preferible una pregunta repetida a perder
    una decisión.
    """
    referencia = [texto for texto in lista_referencia if texto and texto.strip()]
    clave_referencia = {_clave_texto(texto) for texto in referencia}
    candidata: list[str] = []
    clave_candidata: set[str] = set()
    for texto in lista_decision:
        clave = _clave_texto(texto)
        if clave in clave_referencia or clave in clave_candidata or _mismo_tema_por_palabra(texto, referencia):
            continue
        clave_candidata.add(clave)
        candidata.append(texto)
    if not candidata or not referencia:
        return candidata
    similitud = _similitud_decision(candidata, referencia)
    if similitud is None:
        return candidata
    queda = [texto for texto, valor in zip(candidata, similitud) if valor < UMBRAL_SIMILITUD_DECISION]
    if len(queda) < len(candidata):
        logger.info("Decisiones del Asesor descartadas por repetir preguntas de Negocio: %d.", len(candidata) - len(queda))
    return queda


def _impacto_vigente(state: Mapping[str, Any]) -> list[Any]:
    """El impacto en otros módulos tal como está ahora (el del Asesor, o el que el Redactor actualizó)."""
    return list((state.get("technical_assessment") or {}).get("impacto_negocio", []))


def _devolucion_en_curso(state: Mapping[str, Any]) -> str | None:
    """El motivo de la última devolución del PO, para que el Redactor diga cómo la atendió."""
    devoluciones = state.get("devoluciones_po") or []
    return devoluciones[-1].get("motivo") if devoluciones else None


def _seguimiento_hu(state: Mapping[str, Any], decision: POApprovalSubmission) -> dict[str, Any]:
    """Lo que queda en la HU aprobada además de la historia: lo útil para el grooming y la implementación.

    Las observaciones de control de calidad del Redactor no se guardan: sirvieron para revisar la historia.
    El impacto en otros módulos tampoco: queda cubierto por los criterios de aceptación de la historia.
    """
    analisis = state.get("analyst_response") or {}
    return {
        "beneficios": list(analisis.get("beneficios") or []),
        "decisiones_impacto": [
            {"pregunta": item["pregunta"], "respuesta": item["respuesta"]} for item in state.get("impact_decisions", [])
        ],
        "supuestos_po": list(analisis.get("supuesto_validar_po") or []),
        "notas": list(state.get("notas_hu") or []),
        "devoluciones_po": list(state.get("devoluciones_po") or []),
        "nota_aprobacion": decision.reason,
        "aprobada_el": _hoy(),
    }


class WorkflowNotInterruptedError(RuntimeError):
    """A resume was attempted while the workflow had no human interrupt."""


class WorkflowDependencyError(RuntimeError):
    """A required repository or agent dependency failed during workflow execution."""


def _public_snapshot(state: Mapping[str, Any]) -> WorkflowSnapshot:
    allowed = {
        "workflow_id", "mode", "status", "current_stage", "active_agent",
        "pending_questions", "analyst_response", "draft_story", "review_observations",
        "ultima_revision", "notas_hu", "devoluciones_po",
        "technical_assessment", "impact_decisions", "completion_reason",
        "po_decision", "persistence_result",
        "change_recommendation", "change_decision", "change_persistence_result",
        "change_request", "approved_story_id",
    }
    return WorkflowSnapshot.model_validate({key: value for key, value in state.items() if key in allowed})


def _trace_stage(
    observability: Observability | None,
    state: WorkflowState,
    *,
    stage: WorkflowStage,
    agent: AgentId,
) -> None:
    if observability is None:
        return
    trace = observability.start_turn(
        conversation_id=state.get("workflow_id", "unknown"),
        request_id=state.get("request_id", "unknown"),
        turn_id=state.get("workflow_id", "unknown"),
    )
    operation = trace.operation(
        kind="chain", name="workflow-stage", metadata={"stage": stage.value, "agent_id": agent.value}
    )
    operation.finish(status="ready", metadata={"stage": stage.value, "agent_id": agent.value})
    trace.finish(status="ready", metadata={"stage": stage.value, "agent_id": agent.value})


def _analysis_state_from_approved_hu(state: WorkflowState) -> dict[str, Any]:
    """Build a new analysis request from the approved version and the authorized change request."""
    context = state.get("approved_story_context")
    if not isinstance(context, Mapping):
        raise ValueError("No hay contexto de HU aprobada para el nuevo análisis.")
    payload = {
        "approved_story_id": state.get("approved_story_id"),
        "approved_story": {
            "title": context.get("titulo"),
            "requirement": context.get("requerimiento"),
            "story": context.get("historia"),
            "acceptance_criteria": context.get("criterios"),
            "clarifications": context.get("aclaraciones"),
        },
        "change_request": state.get("change_request"),
        "human_return_reason": (state.get("change_decision") or {}).get("reason"),
        "instruction": (
            "Analiza la solicitud frente a la versión aprobada. Conserva los hechos provistos, "
            "separa lo conocido de lo faltante y pregunta lo necesario. La versión aprobada no "
            "se reemplaza hasta una nueva aprobación humana explícita."
        ),
    }
    return {"requirement_input": json.dumps(payload, ensure_ascii=False, separators=(",", ":"))}


def build_workflow_graph(
    *,
    checkpointer: InMemorySaver | None = None,
    observability: Observability | None = None,
    analyst: AnalystNode | None = None,
    draft: DraftNode | None = None,
    review: ReviewNode | None = None,
    advisor: TechnicalAdvisorNode | None = None,
    change_manager: ChangeManagerNode | None = None,
    repository: Any | None = None,
    knowledge_retriever: Any | None = None,
    buscador_hu_parecida: Callable[[str, Iterable[str]], Mapping[str, Any] | None] | None = None,
    preparar_codigo: Callable[[str], Any] | None = None,
):
    """Compile pre/post-grooming orchestration with injectable agents and repository.

    ``preparar_codigo(sistema_id)`` deja lista la copia del código del sistema de la HU antes de que trabajen los
    agentes (la descarga si falta o está vieja). Cada paso fija el sistema de la HU para las herramientas MCP.
    """
    writer = RedactorRevisorService()
    technical_advisor = AsesorTecnicoService()
    manager = GestorCambiosService()
    repository_instance = repository

    if knowledge_retriever is not None:
        # Solo pruebas/diagnóstico: el conocimiento siempre llega por los servidores MCP de cada agente;
        # este recuperador se instala detrás de ellos (transporte MCP en memoria).
        from agentes.conocimiento.retrieval import establecer_recuperador

        establecer_recuperador(knowledge_retriever)

    async def codigo_listo(state: WorkflowState) -> None:
        """El código del sistema disponible antes de cada agente; si no se puede, los agentes siguen sin él."""
        sistema_id = state.get("sistema_id")
        if preparar_codigo is None or not sistema_id:
            return
        try:
            await asyncio.to_thread(preparar_codigo, sistema_id)
        except Exception as exc:  # Sin código el Asesor lo anota como pendiente técnico; la HU no se detiene.
            logger.warning("codigo_sistema_no_preparado", extra={"event": "codigo_sistema_no_preparado", "error": type(exc).__name__})

    async def call_analyst(state: WorkflowState) -> AgentTurnResponse | Mapping[str, Any]:
        if analyst is None:
            raise RuntimeError("El nodo Analista requiere el adaptador de run_turn.")
        await codigo_listo(state)  # el Analista puede consultar al Asesor durante su ciclo
        # Cada agente se reintenta solo ante fallos pasajeros (ver core/reintento.py).
        return await con_reintento(AgentId.ANALYST.value, lambda: analyst(state))

    def analysis_with_impact(state: WorkflowState) -> dict[str, Any]:
        """Lo que el Redactor recibe: el análisis, el impacto en otros módulos, las decisiones tomadas y cada
        respuesta de Negocio tal como la dio (antes solo llegaba el resumen del Analista y una regla podía perderse)."""
        return {
            **dict(state["analyst_response"]),
            "impacto_en_otros_modulos": _impacto_vigente(state),
            "decisiones_de_impacto": [
                {"pregunta": item["pregunta"], "respuesta": item["respuesta"]}
                for item in state.get("impact_decisions", [])
            ],
            "respuestas_de_negocio": [
                {"pregunta": item.get("question", ""), "respuesta": item.get("answer", "")}
                for item in state.get("business_clarifications", []) if item.get("answer")
            ],
        }

    async def call_draft(
        state: WorkflowState, evidencia: list[dict[str, Any]] | None = None,
    ) -> StoryDraftContent | Mapping[str, Any]:
        if draft is not None:
            return await con_reintento(AgentId.WRITER_REVIEWER.value, lambda: draft(state))
        # El Redactor-Revisor decide qué consultar en su servidor MCP (RAG detrás); la evidencia queda en
        # ``evidencia`` para que la revisión la reutilice sin volver a consultar.
        return await con_reintento(AgentId.WRITER_REVIEWER.value, lambda: writer.draft(
            requirement=state["requirement_input"] or "",
            analyst_response=analysis_with_impact(state),
            previous_story=state.get("draft_story"),
            observations=state.get("review_observations", []),
            evidencia_salida=evidencia,
        ))

    async def call_review(state: WorkflowState) -> StoryReviewOutput | Mapping[str, Any]:
        if review is not None:
            return await con_reintento(AgentId.WRITER_REVIEWER.value, lambda: review(state))
        return await con_reintento(AgentId.WRITER_REVIEWER.value, lambda: writer.review(
            requirement=state["requirement_input"] or "",
            analyst_response=analysis_with_impact(state),
            story=state["draft_story"],
            devolucion_po=_devolucion_en_curso(state),
            evidencia_previa=state.get("evidencia_redactor"),
        ))

    async def call_advisor(state: WorkflowState) -> TechnicalAssessment | Mapping[str, Any]:
        if advisor is not None:
            return await con_reintento(AgentId.TECHNICAL_ADVISOR.value, lambda: advisor(state))
        await codigo_listo(state)
        analysis = (state.get("analyst_response") or {}).get("analisis", {})
        return await con_reintento(AgentId.TECHNICAL_ADVISOR.value, lambda: technical_advisor.assess(
            requirement=state.get("requirement_input") or "",
            story={
                "analisis_validado": analysis,
                # Lo que el Analista no le pregunta a Negocio porque solo se sabe revisando el sistema.
                "temas_para_verificar": (state.get("analyst_response") or {}).get("para_asesor", []),
                # Lo que el Analista ya le va a preguntar a Negocio: el Asesor no lo repite como decisión.
                "preguntas_ya_enviadas_a_negocio": [
                    item.get("pregunta", "") for item in state.get("pending_questions", []) if item.get("pregunta")
                ],
                "aclaraciones_de_negocio": [
                    {"pregunta": item.get("question", ""), "respuesta": item.get("answer", "")}
                    for item in state.get("business_clarifications", [])
                ],
                **({"historia_en_borrador": state["draft_story"]} if state.get("draft_story") else {}),
                **({"product_owner_feedback": state["po_feedback"]} if state.get("po_feedback") else {}),
            },
        ))

    def get_repository() -> Any:
        nonlocal repository_instance
        if repository_instance is None:
            from agentes.analista.memory.repositorio import RepositorioHU

            repository_instance = RepositorioHU()
        return repository_instance

    buscar_parecida = buscador_hu_parecida or buscador_desde_repositorio(get_repository)

    async def _hu_parecida(state: WorkflowState) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        """La HU aprobada casi igual al requerimiento. Se busca una vez (primer análisis) y se conserva."""
        if state.get("hu_parecida_revisada"):
            return state.get("hu_parecida"), {}
        excluir = [str(item) for item in (state.get("workflow_id"), state.get("approved_story_id")) if item]
        try:
            encontrada = await asyncio.to_thread(buscar_parecida, state.get("requirement_input") or "", excluir)
            parecida = HuParecida.model_validate(encontrada).model_dump(mode="json") if encontrada else None
        except Exception as exc:  # El aviso es opcional: si falla, el flujo sigue sin él.
            logger.warning("hu_parecida_no_disponible", extra={"event": "hu_parecida_no_disponible", "error": type(exc).__name__})
            parecida = None
        return parecida, {"hu_parecida": parecida, "hu_parecida_revisada": True}

    def prepare_pre_grooming(state: WorkflowState) -> dict[str, Any]:
        if FlowMode(state["mode"]) != FlowMode.PRE_GROOMING:
            raise ValueError("El modo no corresponde al nodo pre_grooming.")
        stage, agent = WorkflowStage.ANALYST, AgentId.ANALYST
        _trace_stage(observability, state, stage=stage, agent=agent)
        return {"current_stage": stage, "active_agent": agent, "status": WorkflowStatus.READY}

    def prepare_post_grooming(state: WorkflowState) -> dict[str, Any]:
        if FlowMode(state["mode"]) != FlowMode.POST_GROOMING:
            raise ValueError("El modo no corresponde al nodo post_grooming.")
        stage, agent = WorkflowStage.CHANGE_MANAGER, AgentId.CHANGE_MANAGER
        _trace_stage(observability, state, stage=stage, agent=agent)
        return {"current_stage": stage, "active_agent": agent, "status": WorkflowStatus.READY}

    async def change_manager_node(state: WorkflowState) -> dict[str, Any]:
        approved_story_id = state.get("approved_story_id")
        change_request = state.get("change_request")
        if not approved_story_id or not change_request:
            raise ValueError("El Gestor de Cambios requiere la referencia aprobada y la solicitud.")
        repository_ref = get_repository()
        try:
            approved_story = repository_ref.obtener_hu(approved_story_id)
        except Exception as exc:
            from agentes.analista.memory.repositorio import RepositorioError

            if isinstance(exc, RepositorioError) and exc.not_found:
                raise ValueError("La HU aprobada no existe en el Repositorio.") from exc
            raise WorkflowDependencyError("No se pudo consultar la HU aprobada.") from exc
        if not isinstance(approved_story, Mapping) or approved_story.get("id") != approved_story_id:
            raise WorkflowDependencyError("El Repositorio no devolvió la HU aprobada solicitada.")
        if change_manager is None:
            await codigo_listo(state)  # el Gestor puede pedir criterio al Asesor
            # El Gestor consulta HU aprobadas, lecciones y checklist por MCP, y puede pedir criterio al Asesor.
            recommendation = await con_reintento(AgentId.CHANGE_MANAGER.value, lambda: manager.evaluate(
                approved_story_id=approved_story_id,
                change_request=change_request,
                repository=repository_ref,
                approved_story=approved_story,
            ))
        else:
            recommendation = await con_reintento(AgentId.CHANGE_MANAGER.value, lambda: change_manager(state, repository_ref))
        recommendation = ChangeRecommendation.model_validate(recommendation)
        context = {
            key: approved_story[key] for key in (
                "id", "titulo", "tipo_informacion", "requerimiento", "historia", "criterios", "aclaraciones",
                "aprobada_en",
            ) if key in approved_story
        }
        _trace_stage(observability, state, stage=WorkflowStage.CHANGE_MANAGER, agent=AgentId.CHANGE_MANAGER)
        # Lo que sigue ya es una persona (la decisión del cambio): la alerta se muestra ahí, sin otra pausa.
        alerta = await evaluar_confianza(AgentId.CHANGE_MANAGER.value, recommendation, pausa=False)
        return {
            "alerta_confianza": reemplazar_alerta(state.get("alerta_confianza"), AgentId.CHANGE_MANAGER.value, alerta),
            "approved_story_context": context,
            "change_recommendation": recommendation.model_dump(mode="json"),
            "current_stage": WorkflowStage.HUMAN_DECISION,
            "active_agent": AgentId.CHANGE_MANAGER,
            "status": WorkflowStatus.INTERRUPTED,
        }

    def human_change_decision_node(state: WorkflowState) -> dict[str, Any]:
        recommendation = ChangeRecommendation.model_validate(state.get("change_recommendation"))
        raw_decision = interrupt({
            "kind": "change_decision",
            "alerta_confianza": state.get("alerta_confianza") or [],
            "recommendation": recommendation.model_dump(mode="json"),
            "decisions": [item.value for item in ChangeDecision],
            "lesson_decisions": ["aprobar", "rechazar"],
        })
        decision = ChangeDecisionSubmission.model_validate(raw_decision)
        if any(item.index >= len(recommendation.lessons_proposed) for item in decision.lesson_decisions):
            raise ValueError("La decisión incluye una lección que no fue propuesta.")
        route = "apply" if decision.decision == ChangeDecision.APPLY else (
            "analyze" if decision.decision == ChangeDecision.RETURN else "end"
        )
        updates: dict[str, Any] = {
            "change_decision": decision.model_dump(mode="json"),
            "change_route": route,
            "current_stage": WorkflowStage.HUMAN_DECISION,
            "active_agent": AgentId.CHANGE_MANAGER,
            "status": WorkflowStatus.RUNNING if route != "end" else WorkflowStatus.CANCELLED,
            "completion_reason": decision.reason if route == "end" else None,
        }
        if route == "end":
            updates["change_persistence_result"] = ChangePersistenceResult(
                status="rejected",
            ).model_dump(mode="json")
        elif route == "analyze":
            updates.update(_analysis_state_from_approved_hu(state))
        _trace_stage(observability, state, stage=WorkflowStage.HUMAN_DECISION, agent=AgentId.CHANGE_MANAGER)
        return updates

    def apply_change_decision_node(state: WorkflowState) -> dict[str, Any]:
        recommendation = ChangeRecommendation.model_validate(state.get("change_recommendation"))
        decision = ChangeDecisionSubmission.model_validate(state.get("change_decision"))
        if decision.decision != ChangeDecision.APPLY:
            raise ValueError("El nodo de aplicación requiere autorización humana explícita.")
        if any(item.index >= len(recommendation.lessons_proposed) for item in decision.lesson_decisions):
            raise ValueError("La decisión incluye una lección que no fue propuesta.")
        lessons = [
            {
                "categoria": item.category,
                "pregunta_sugerida": item.suggested_question,
                "terminos": item.terms,
            }
            for item in recommendation.lessons_proposed
        ]
        repository_ref = get_repository()
        try:
            result = repository_ref.registrar_cambio(
                hu_id=state["approved_story_id"],
                solicitud=state["change_request"],
                clasificacion=recommendation.recommendation.value,
                causa_raiz=lessons[0]["categoria"] if lessons else "",
                lecciones_propuestas=lessons,
                cambio_id=state["workflow_id"],
                incluir_ids_lecciones=True,
            )
            lesson_ids = result.get("leccion_ids") or ([result["leccion_id"]] if result.get("leccion_id") else [])
            if len(lesson_ids) != len(lessons):
                raise ValueError("El Repositorio devolvió IDs de lección incompatibles.")
            for lesson_decision in decision.lesson_decisions:
                repository_ref.decidir_leccion(
                    lesson_ids[lesson_decision.index], lesson_decision.decision.value,
                )
        except Exception:
            persisted = ChangePersistenceResult(
                status="failed", error_code="REPOSITORY_UNAVAILABLE",
            )
            logger.warning("workflow_change_apply_failed", extra={
                "event": "workflow_change_apply_failed", "error_code": "REPOSITORY_UNAVAILABLE",
            })
            return {
                "change_persistence_result": persisted.model_dump(mode="json"),
                "current_stage": WorkflowStage.APPLY_DECISION,
                "active_agent": AgentId.CHANGE_MANAGER,
                "status": WorkflowStatus.FAILED,
                "completion_reason": "No fue posible registrar la decisión autorizada.",
                "change_route": "end",
            }

        try:
            persisted = ChangePersistenceResult(
                status="recorded", change_id=result["solicitud_id"], lesson_ids=lesson_ids,
            )
        except Exception:
            persisted = ChangePersistenceResult(
                status="failed", error_code="REPOSITORY_RESPONSE_INVALID",
            )
            return {
                "change_persistence_result": persisted.model_dump(mode="json"),
                "current_stage": WorkflowStage.APPLY_DECISION,
                "active_agent": AgentId.CHANGE_MANAGER,
                "status": WorkflowStatus.FAILED,
                "completion_reason": "El Repositorio devolvió un resultado inválido.",
                "change_route": "end",
            }

        updates: dict[str, Any] = {
            "change_persistence_result": persisted.model_dump(mode="json"),
            "current_stage": WorkflowStage.APPLY_DECISION,
            "active_agent": AgentId.CHANGE_MANAGER,
            "status": WorkflowStatus.COMPLETED,
            "completion_reason": "La solicitud autorizada quedó registrada.",
            "change_route": "end",
        }
        if recommendation.recommendation.value == "cambio_alcance":
            updates.update(_analysis_state_from_approved_hu(state))
            updates.update({
                "current_stage": WorkflowStage.ANALYST,
                "active_agent": AgentId.ANALYST,
                "status": WorkflowStatus.RUNNING,
                "completion_reason": None,
                "change_route": "analyze",
            })
        _trace_stage(observability, state, stage=WorkflowStage.APPLY_DECISION, agent=AgentId.CHANGE_MANAGER)
        return updates

    async def _con_confianza(state: WorkflowState, updates: dict[str, Any], salida: Any, *, nodo: str,
                             agente: AgentId, etapa: WorkflowStage) -> dict[str, Any]:
        """Escalado por baja confianza. Si lo que sigue es otro agente, pausa para que una persona decida; si ya
        sigue una persona (Negocio), la alerta viaja en esa decisión."""
        siguiente_es_agente = updates.get("status") == WorkflowStatus.RUNNING
        alerta = await evaluar_confianza(agente.value, salida, pausa=siguiente_es_agente)
        updates["alerta_confianza"] = reemplazar_alerta(state.get("alerta_confianza"), agente.value, alerta)
        updates["pausa_confianza"] = None
        if alerta and siguiente_es_agente:
            updates["pausa_confianza"] = {
                "nodo": nodo, "etapa": etapa.value, "agente": agente.value,
                "etapa_siguiente": WorkflowStage(updates["current_stage"]).value,
                "agente_siguiente": AgentId(updates["active_agent"]).value,
                "estado_siguiente": WorkflowStatus(updates["status"]).value,
            }
            updates.update({
                "current_stage": WorkflowStage.CONFIDENCE_REVIEW, "active_agent": agente,
                "status": WorkflowStatus.INTERRUPTED,
            })
        return updates

    async def confidence_review_node(state: WorkflowState) -> dict[str, Any]:
        """Pausa: un agente declaró baja confianza y lo que seguía era otro agente. Una persona decide."""
        pausa = dict(state.get("pausa_confianza") or {})
        alerta = [item for item in state.get("alerta_confianza") or [] if item.get("agente") == pausa.get("agente")]
        raw = interrupt({
            "kind": "baja_confianza",
            "alerta_confianza": alerta,
            "decisions": [item.value for item in DecisionConfianza],
        })
        decision = ConfianzaDecisionSubmission.model_validate(raw)
        await registrar_decision(pausa.get("agente", ""), decision.decision)
        _trace_stage(observability, state, stage=WorkflowStage.CONFIDENCE_REVIEW, agent=AgentId(pausa["agente"]))
        updates: dict[str, Any] = {
            "pausa_confianza": None,
            "decision_confianza": {**decision.model_dump(mode="json"), "agente": pausa.get("agente"),
                                   "nodo": pausa.get("nodo")},
            # La persona ya vio esta alerta: no se repite en la próxima decisión.
            "alerta_confianza": reemplazar_alerta(state.get("alerta_confianza"), pausa.get("agente", ""), None),
        }
        if decision.decision == DecisionConfianza.CONTINUAR:
            updates.update({
                "current_stage": WorkflowStage(pausa["etapa_siguiente"]),
                "active_agent": AgentId(pausa["agente_siguiente"]),
                "status": WorkflowStatus(pausa["estado_siguiente"]),
            })
        elif decision.decision == DecisionConfianza.REPETIR:
            updates.update({
                "current_stage": WorkflowStage(pausa["etapa"]), "active_agent": AgentId(pausa["agente"]),
                "status": WorkflowStatus.RUNNING,
            })
        else:
            nombre = (alerta[0]["nombre"] if alerta else "Un agente")
            updates.update({
                "current_stage": WorkflowStage(pausa["etapa"]), "active_agent": AgentId(pausa["agente"]),
                "status": WorkflowStatus.CANCELLED,
                "completion_reason": (f"Se detuvo el flujo para terminar la historia en modo manual: {nombre} "
                                      "tenía baja confianza."),
            })
        return updates

    def _limpiar_alerta(nodo: Callable[[WorkflowState], dict[str, Any]]) -> Callable[[WorkflowState], dict[str, Any]]:
        """Después de una decisión humana, las alertas de confianza que vio esa persona ya quedaron atendidas."""
        def envuelto(state: WorkflowState) -> dict[str, Any]:
            return {**nodo(state), "alerta_confianza": []}
        envuelto.__name__ = nodo.__name__
        return envuelto

    def _avisos_de_seguridad(state: WorkflowState, response: AgentTurnResponse) -> tuple[AgentTurnResponse, list[str]]:
        """Lo que se pidió y no puede ir en la HU: lo que vio el Analista más el detector (segunda capa). Lo nuevo
        se anota en la bitácora de seguridad una sola vez por flujo."""
        texto = [state.get("requirement_input") or "",
                 *(item.get("answer", "") for item in state.get("latest_business_answers", []))]
        lista = list(dict.fromkeys([*response.aviso_seguridad, *dato_sensible.detectar(texto)]))[:10]
        anotado = list(state.get("aviso_seguridad") or [])
        nuevo = [item for item in lista if item not in anotado]
        if nuevo:
            anotar_evento(EVENTO_DATO_SENSIBLE, f"Flujo {state['workflow_id']}",
                          "Se pidió incluir en la historia algo que no puede ir en ella: " + " ".join(nuevo))
        return response.model_copy(update={"aviso_seguridad": lista}), list(dict.fromkeys([*anotado, *lista]))

    async def analyst_node(state: WorkflowState) -> dict[str, Any]:
        response = AgentTurnResponse.model_validate(await call_analyst(state))
        response, aviso_anotado = _avisos_de_seguridad(state, response)
        if response.fuera_de_alcance and not state.get("alcance_confirmado"):
            # El requerimiento no corresponde al sistema: no se consulta al Asesor ni se le pregunta a Negocio.
            _trace_stage(observability, state, stage=WorkflowStage.ANALYST, agent=AgentId.ANALYST)
            updates = {
                "analyst_response": response.model_dump(mode="json"),
                "analyst_ready": False,
                "pending_questions": [],
                "aviso_seguridad": aviso_anotado,
                "current_stage": WorkflowStage.OUT_OF_SCOPE,
                "active_agent": AgentId.ANALYST,
                "status": WorkflowStatus.INTERRUPTED,
                "completion_reason": None,
            }
            return await _con_confianza(state, updates, response, nodo="analyst", agente=AgentId.ANALYST,
                                        etapa=WorkflowStage.ANALYST)
        parecida, anotar_parecida = await _hu_parecida(state)
        if parecida:
            response = response.model_copy(update={"hu_parecida": HuParecida.model_validate(parecida)})
        pending = [question.model_dump(mode="json") for question in response.preguntas
                   if question.estado == QuestionState.PENDING]
        ready = response.listo_para_redactor and not pending
        decision_abierta = bool(state.get("decisiones_pendientes"))
        if (pending or ready) and not state.get("asesor_ejecutado"):
            # Trabajo en equipo: el Asesor revisa el sistema después del primer análisis, antes de ir a Negocio.
            stage, agent, status = WorkflowStage.TECHNICAL_ADVISOR, AgentId.TECHNICAL_ADVISOR, WorkflowStatus.RUNNING
        elif pending or decision_abierta:
            stage, agent, status = WorkflowStage.BUSINESS_WAIT, AgentId.ANALYST, WorkflowStatus.INTERRUPTED
        elif ready:
            stage, agent, status = WorkflowStage.WRITER, AgentId.WRITER_REVIEWER, WorkflowStatus.RUNNING
        else:
            # Fail closed: without an open question there is no valid Business interrupt to resume.
            stage, agent, status = WorkflowStage.ANALYST, AgentId.ANALYST, WorkflowStatus.FAILED
        _trace_stage(observability, state, stage=WorkflowStage.ANALYST, agent=AgentId.ANALYST)
        updates = {
            "analyst_response": response.model_dump(mode="json"),
            "analyst_ready": ready,
            "pending_questions": pending,
            "aviso_seguridad": aviso_anotado,
            **anotar_parecida,
            "current_stage": stage,
            "active_agent": agent,
            "status": status,
            "completion_reason": None if ready or pending else "El Analista reportó vacíos sin preguntas pendientes.",
        }
        return await _con_confianza(state, updates, response, nodo="analyst", agente=AgentId.ANALYST,
                                    etapa=WorkflowStage.ANALYST)

    def scope_review_node(state: WorkflowState) -> dict[str, Any]:
        """Pausa: el Analista dice que el requerimiento no corresponde al sistema. El PO cierra o sigue."""
        analista = state.get("analyst_response") or {}
        raw = interrupt({
            "kind": "fuera_de_alcance",
            "motivo_fuera_de_alcance": analista.get("motivo_fuera_de_alcance") or "",
            "alerta_confianza": state.get("alerta_confianza") or [],
            "decisions": [item.value for item in AlcanceDecision],
        })
        decision = AlcanceDecisionSubmission.model_validate(raw)
        _trace_stage(observability, state, stage=WorkflowStage.OUT_OF_SCOPE, agent=AgentId.ANALYST)
        updates: dict[str, Any] = {"decision_alcance": decision.model_dump(mode="json")}
        if decision.decision == AlcanceDecision.CERRAR:
            motivo = analista.get("motivo_fuera_de_alcance") or "no corresponde al sistema"
            updates.update({
                "current_stage": WorkflowStage.OUT_OF_SCOPE, "active_agent": AgentId.ANALYST,
                "status": WorkflowStatus.CANCELLED,
                "completion_reason": f"Solicitud cerrada por el Product Owner: fuera de alcance. Motivo: {motivo}"[:1000],
            })
        else:
            # Sí corresponde: el Analista vuelve a analizar sabiendo que el PO lo confirmó.
            updates.update({
                "alcance_confirmado": True, "current_stage": WorkflowStage.ANALYST,
                "active_agent": AgentId.ANALYST, "status": WorkflowStatus.RUNNING,
            })
        return updates

    def wait_for_business(state: WorkflowState) -> dict[str, Any]:
        """Una sola ronda para Negocio: las preguntas del Analista y las decisiones del Asesor, juntas."""
        lista_analista = [{**item, "origen": "analista"} for item in state.get("pending_questions", [])]
        lista_decision = list(state.get("decisiones_pendientes", []))
        payload = {
            "kind": "business_answers",
            "alerta_confianza": state.get("alerta_confianza") or [],
            "questions": [*lista_analista, *lista_decision],
            "impacto_negocio": (state.get("technical_assessment") or {}).get("impacto_negocio", []),
            "aviso_seguridad": list(state.get("aviso_seguridad") or []),
            "ronda": _ronda_de_negocio(state),
            "max_answer_chars": 1000,
            "max_total_chars": 6000,
        }
        raw_answers = interrupt(payload)
        answers = BusinessAnswerSubmission.model_validate(raw_answers)
        id_analista = {item["question_id"] for item in lista_analista}
        decision_por_id = {item["question_id"]: item["pregunta"] for item in lista_decision}
        supplied_ids = {item.question_id for item in answers.answers}
        if not supplied_ids or not supplied_ids <= id_analista | set(decision_por_id):
            raise ValueError("La respuesta incluye preguntas que no están pendientes en este workflow.")
        _trace_stage(observability, state, stage=WorkflowStage.BUSINESS_WAIT, agent=AgentId.ANALYST)

        respuesta_decision = [item for item in answers.answers if item.question_id in decision_por_id]
        decision_tomada = [
            *state.get("impact_decisions", []),
            *({"question_id": item.question_id, "pregunta": decision_por_id[item.question_id], "respuesta": item.answer}
              for item in respuesta_decision),
        ]
        decision_restante = [item for item in lista_decision if item["question_id"] not in supplied_ids]
        updates: dict[str, Any] = {
            "impact_decisions": decision_tomada,
            "decisiones_pendientes": decision_restante,
            "status": WorkflowStatus.RUNNING,
        }
        respuesta_analista = [item for item in answers.answers if item.question_id in id_analista]
        if respuesta_analista:
            questions_by_id = {item["question_id"]: item.get("pregunta", "") for item in lista_analista}
            enriched_answers = [
                {**item.model_dump(mode="json"), "question": questions_by_id.get(item.question_id, item.question_id)}
                for item in respuesta_analista
            ]
            clarification_by_id = {
                item["question_id"]: item for item in state.get("business_clarifications", [])
            }
            clarification_by_id.update({item["question_id"]: item for item in enriched_answers})
            updates.update({
                "latest_business_answers": enriched_answers,
                "business_clarifications": list(clarification_by_id.values()),
                "current_stage": WorkflowStage.ANALYST,
                "active_agent": AgentId.ANALYST,
            })
        else:
            # Solo se respondieron decisiones del Asesor: el Analista no tiene nada nuevo que analizar.
            updates.update({"current_stage": WorkflowStage.WRITER, "active_agent": AgentId.WRITER_REVIEWER})
        return updates

    async def writer_node(state: WorkflowState) -> dict[str, Any]:
        evidencia: list[dict[str, Any]] = []
        content = StoryDraftContent.model_validate(await call_draft(state, evidencia))
        # La plantilla ya muestra «Como»: se quita si el modelo lo repitió al inicio del rol.
        rol = re.sub(r"^\s*como\s+", "", content.como, flags=re.IGNORECASE).strip() or content.como
        # Igual con «Dado que»: el criterio no debe empezar con «que» (se leería «Dado que que…»).
        criterios = [
            criterio.model_copy(update={"dado": _sin_que_inicial(criterio.dado)}) for criterio in content.criterios
        ]
        content = content.model_copy(update={"como": rol, "criterios": criterios})
        # El impacto que el PO ve queda al día con lo que Negocio decidió (sin volver a llamar al Asesor).
        assessment = dict(state.get("technical_assessment") or {})
        if content.impacto_actualizado and assessment:
            assessment["impacto_negocio"] = [item.model_dump(mode="json") for item in content.impacto_actualizado]
        previous = DraftStory.model_validate(state["draft_story"]) if state.get("draft_story") else None
        round_number = min(previous.review_round + 1, MAXIMO_RONDA_CORRECCION) if previous else 0
        story = DraftStory(
            **content.model_dump(exclude={"impacto_actualizado"}),
            review_status=ReviewStatus.DRAFT,
            review_round=round_number,
            observations=state.get("review_observations", []),
        )
        _trace_stage(observability, state, stage=WorkflowStage.WRITER, agent=AgentId.WRITER_REVIEWER)
        return {
            "draft_story": story.model_dump(mode="json"),
            # La revisión usa la evidencia de esta redacción (None si no se consultó: entonces consulta ella).
            "evidencia_redactor": evidencia if draft is None else None,
            **({"technical_assessment": assessment} if content.impacto_actualizado and assessment else {}),
            "current_stage": WorkflowStage.REVIEW,
            "active_agent": AgentId.WRITER_REVIEWER,
            "status": WorkflowStatus.RUNNING,
        }

    async def reviewer_node(state: WorkflowState) -> dict[str, Any]:
        result = StoryReviewOutput.model_validate(await call_review(state))
        story = DraftStory.model_validate(state["draft_story"])
        # Solo cuenta lo nuevo: una observación que repite una de una ronda anterior ya se atendió al corregir.
        anterior = list(state.get("review_observations", []))
        nueva = [texto for texto in result.observations if not _mismo_tema_por_palabra(texto, anterior)] \
            if result.requires_correction else list(result.observations)
        hay_defecto = result.requires_correction and bool(nueva)
        observations = (anterior + nueva)[-20:]
        # Una sola ronda de corrección: después decide el PO (cada ronda cuesta una redacción y una revisión).
        at_limit = story.review_round >= MAXIMO_RONDA_CORRECCION
        needs_attention = hay_defecto and at_limit
        status = (
            ReviewStatus.NEEDS_ATTENTION if needs_attention else
            ReviewStatus.DRAFT if hay_defecto else ReviewStatus.REVIEWED
        )
        revised_story = story.model_copy(update={"review_status": status, "observations": nueva})
        should_correct = hay_defecto and not at_limit
        # Cada revisión reemplaza las notas para la HU: la última versión de la historia es la que vale.
        notas: list[dict[str, Any]] = []
        # Lo de planificación que mencionó Negocio (fecha de entrega, prioridad) queda como nota, no en la historia.
        lista_planificacion = [
            NotaHu(tipo="planificacion", texto=texto[:500])
            for texto in (state.get("analyst_response") or {}).get("nota_planificacion", []) if texto.strip()
        ]
        for nota in [*result.notas_hu, *lista_planificacion]:
            if all(nota.texto.casefold() != previa["texto"].casefold() for previa in notas):
                notas.append(nota.model_dump(mode="json"))
        devoluciones = [dict(item) for item in state.get("devoluciones_po", [])]
        if result.atencion_devolucion and devoluciones:
            devoluciones[-1]["atencion"] = result.atencion_devolucion
        stage = WorkflowStage.WRITER if should_correct else WorkflowStage.PO_APPROVAL
        workflow_status = WorkflowStatus.RUNNING if should_correct else WorkflowStatus.INTERRUPTED
        _trace_stage(observability, state, stage=WorkflowStage.REVIEW, agent=AgentId.WRITER_REVIEWER)
        # Si vuelve a redactar, la confianza de esta pasada no aplica; si va al PO, él ve la alerta al decidir.
        alerta = None if should_correct else await evaluar_confianza(AgentId.WRITER_REVIEWER.value, result, pausa=False)
        return {
            "alerta_confianza": reemplazar_alerta(state.get("alerta_confianza"), AgentId.WRITER_REVIEWER.value, alerta),
            "draft_story": revised_story.model_dump(mode="json"),
            "review_observations": observations,
            # El PO ve solo lo que esta revisión encontró de nuevo, no lo que ya se corrigió en rondas anteriores.
            "ultima_revision": nueva,
            "notas_hu": notas,
            "devoluciones_po": devoluciones,
            "review_requires_correction": should_correct,
            "completion_reason": "La revisión agotó su ronda de corrección; requiere revisión del PO." if needs_attention else None,
            "current_stage": stage,
            "active_agent": AgentId.WRITER_REVIEWER,
            "status": workflow_status,
        }

    async def technical_advisor_node(state: WorkflowState) -> dict[str, Any]:
        """El Asesor revisa el sistema; sus decisiones se suman a las preguntas de Negocio en la misma ronda."""
        assessment = TechnicalAssessment.model_validate(await call_advisor(state))
        _trace_stage(observability, state, stage=WorkflowStage.TECHNICAL_ADVISOR,
                     agent=AgentId.TECHNICAL_ADVISOR)
        # Una decisión que repite lo que el Analista ya pregunta (o que Negocio ya respondió) no se muestra.
        referencia = [
            *(item.get("pregunta", "") for item in state.get("pending_questions", [])),
            *(item.get("question", "") for item in state.get("business_clarifications", [])),
        ]
        lista_texto = await asyncio.to_thread(_decision_sin_repetir, list(assessment.decision_pendiente), referencia)
        decision = [
            {"question_id": f"decision-{index + 1}", "categoria": "Decisión de impacto", "pregunta": texto,
             "origen": "asesor_tecnico"}
            for index, texto in enumerate(lista_texto)
        ]
        hay_pregunta = bool(state.get("pending_questions")) or bool(decision)
        if hay_pregunta:
            stage, agent, status = WorkflowStage.BUSINESS_WAIT, AgentId.ANALYST, WorkflowStatus.INTERRUPTED
        elif state.get("analyst_ready"):
            stage, agent, status = WorkflowStage.WRITER, AgentId.WRITER_REVIEWER, WorkflowStatus.RUNNING
        else:
            stage, agent, status = WorkflowStage.ANALYST, AgentId.ANALYST, WorkflowStatus.FAILED
        updates = {
            "technical_assessment": assessment.model_dump(mode="json"),
            "asesor_ejecutado": True,
            "impact_decisions": [],
            "decisiones_pendientes": decision,
            "current_stage": stage,
            "active_agent": agent,
            "status": status,
        }
        return await _con_confianza(state, updates, assessment, nodo="technical_advisor",
                                    agente=AgentId.TECHNICAL_ADVISOR, etapa=WorkflowStage.TECHNICAL_ADVISOR)

    def po_approval_node(state: WorkflowState) -> dict[str, Any]:
        """Wait for an explicit, validated human decision before taking any write path."""
        raw_decision = interrupt({
            "kind": "product_owner_approval",
            "alerta_confianza": state.get("alerta_confianza") or [],
            "story": state.get("draft_story"),
            "review_observations": state.get("review_observations", []),
            "ultima_revision": state.get("ultima_revision", []),
            "notas_hu": state.get("notas_hu", []),
            "devoluciones_po": state.get("devoluciones_po", []),
            "impacto_negocio": (state.get("technical_assessment") or {}).get("impacto_negocio", []),
            "decisiones_impacto": state.get("impact_decisions", []),
            "supuesto_validar_po": (state.get("analyst_response") or {}).get("supuesto_validar_po", []),
            # «detener» se sigue aceptando (flujos guardados antes) pero ya no se ofrece: hacía lo mismo que rechazar.
            "decisions": [item.value for item in POApprovalDecision if item != POApprovalDecision.STOP],
            "return_requires_reason": True,
        })
        decision = POApprovalSubmission.model_validate(raw_decision)
        route_by_decision = {
            POApprovalDecision.APPROVE: "repository",
            POApprovalDecision.RETURN_TO_ANALYST: "analyst",
            POApprovalDecision.RETURN_TO_WRITER: "writer",
            POApprovalDecision.RETURN_TO_ADVISOR: "technical_advisor",
            POApprovalDecision.REJECT: "end",
            POApprovalDecision.STOP: "end",
        }
        route = route_by_decision[decision.decision]
        _trace_stage(observability, state, stage=WorkflowStage.PO_APPROVAL,
                     agent=AgentId.TECHNICAL_ADVISOR)
        updates: dict[str, Any] = {
            "po_decision": decision.model_dump(mode="json"),
            "po_route": route,
            "status": WorkflowStatus.RUNNING,
            "completion_reason": None,
        }
        if decision.decision in {POApprovalDecision.REJECT, POApprovalDecision.STOP}:
            updates.update({
                "current_stage": WorkflowStage.PO_APPROVAL,
                "status": WorkflowStatus.CANCELLED,
                "completion_reason": decision.reason or (
                    "El Product Owner rechazó la historia." if decision.decision == POApprovalDecision.REJECT
                    else "El Product Owner detuvo el flujo."
                ),
            })
        elif decision.decision == POApprovalDecision.APPROVE:
            updates["current_stage"] = WorkflowStage.REPOSITORY
        else:
            reason = decision.reason or ""
            updates["po_feedback"] = reason
            destino = {
                POApprovalDecision.RETURN_TO_ANALYST: "analista",
                POApprovalDecision.RETURN_TO_WRITER: "redactor",
                POApprovalDecision.RETURN_TO_ADVISOR: "asesor",
            }[decision.decision]
            devolucion = DevolucionPO(fecha=_hoy(), destino=destino, motivo=reason)
            updates["devoluciones_po"] = [*state.get("devoluciones_po", []), devolucion.model_dump(mode="json")][-10:]
            if decision.decision == POApprovalDecision.RETURN_TO_ANALYST:
                updates.update({"current_stage": WorkflowStage.ANALYST, "active_agent": AgentId.ANALYST})
            elif decision.decision == POApprovalDecision.RETURN_TO_WRITER:
                observations = [*state.get("review_observations", []), f"Observación del Product Owner: {reason}"][-20:]
                updates.update({
                    "current_stage": WorkflowStage.WRITER,
                    "active_agent": AgentId.WRITER_REVIEWER,
                    "review_observations": observations,
                })
            else:
                updates.update({"current_stage": WorkflowStage.TECHNICAL_ADVISOR,
                                "active_agent": AgentId.TECHNICAL_ADVISOR})
        return updates

    def repository_node(state: WorkflowState) -> dict[str, Any]:
        """Persist only after a validated human approval; use workflow UUID as idempotency key."""
        decision = POApprovalSubmission.model_validate(state.get("po_decision"))
        if decision.decision != POApprovalDecision.APPROVE:
            raise ValueError("El repositorio requiere una aprobación explícita del Product Owner.")
        story = DraftStory.model_validate(state.get("draft_story"))
        story_id = str(state.get("approved_story_id") or state["workflow_id"])
        title = story.quiero[:200]
        hu = {
            "id": story_id,
            "titulo": title,
            "tipo_informacion": "Historia de Usuario",
            "requerimiento": state.get("requirement_input") or "",
            "historia": {"asA": story.como, "iWant": story.quiero, "soThat": story.para},
            "criterios": [item.model_dump(mode="json") for item in story.criterios],
            "aclaraciones": [
                {"pregunta": item.get("question", item["question_id"]), "respuesta": item["answer"]}
                for item in state.get("business_clarifications", state.get("latest_business_answers", []))
            ],
            "seguimiento": _seguimiento_hu(state, decision),
            "sistema_id": state.get("sistema_id"),
        }
        nonlocal repository_instance
        change_persistence_result = state.get("change_persistence_result")
        try:
            if repository_instance is None:
                from agentes.analista.memory.repositorio import RepositorioHU

                repository_instance = RepositorioHU()
            if (
                FlowMode(state["mode"]) == FlowMode.POST_GROOMING
                and not state.get("change_persistence_result")
            ):
                recommendation = ChangeRecommendation.model_validate(state.get("change_recommendation"))
                lessons = [
                    {"categoria": item.category, "pregunta_sugerida": item.suggested_question, "terminos": item.terms}
                    for item in recommendation.lessons_proposed
                ]
                change_record = repository_instance.registrar_cambio(
                    hu_id=state["approved_story_id"],
                    solicitud=state["change_request"],
                    clasificacion=recommendation.recommendation.value,
                    causa_raiz=lessons[0]["categoria"] if lessons else "",
                    lecciones_propuestas=lessons,
                    cambio_id=state["workflow_id"],
                    incluir_ids_lecciones=True,
                )
                lesson_ids = change_record.get("leccion_ids") or []
                if len(lesson_ids) != len(lessons):
                    raise ValueError("El Repositorio devolvió IDs de lección incompatibles.")
                change_persistence_result = ChangePersistenceResult(
                    status="recorded", change_id=change_record["solicitud_id"], lesson_ids=lesson_ids,
                ).model_dump(mode="json")
            raw_result = repository_instance.guardar_hu(hu)
        except Exception:
            result = PersistenceResult(
                status="failed", story_id=story_id, title=title, error_code="REPOSITORY_UNAVAILABLE",
            )
            logger.warning("workflow_repository_save_failed", extra={"event": "workflow_repository_save_failed",
                                                                     "error_code": "REPOSITORY_UNAVAILABLE"})
            status = WorkflowStatus.FAILED
            completion_reason = "La aprobación humana se registró, pero no fue posible guardar la HU."
            if (
                FlowMode(state["mode"]) == FlowMode.POST_GROOMING
                and not change_persistence_result
            ):
                change_persistence_result = ChangePersistenceResult(
                    status="failed", error_code="REPOSITORY_UNAVAILABLE",
                ).model_dump(mode="json")
        else:
            try:
                result = PersistenceResult(
                    status="saved",
                    story_id=raw_result["id"],
                    title=raw_result["titulo"],
                    approved_at=raw_result["aprobada_en"],
                )
            except Exception:
                result = PersistenceResult(
                    status="failed", story_id=story_id, title=title,
                    error_code="REPOSITORY_RESPONSE_INVALID",
                )
                logger.warning("workflow_repository_response_invalid", extra={
                    "event": "workflow_repository_response_invalid",
                    "error_code": "REPOSITORY_RESPONSE_INVALID",
                })
                status = WorkflowStatus.FAILED
                completion_reason = "La aprobación humana se registró, pero el Repositorio devolvió un resultado inválido."
            else:
                status = WorkflowStatus.COMPLETED
                completion_reason = "HU aprobada por el Product Owner y guardada en el Repositorio."
        _trace_stage(observability, state, stage=WorkflowStage.REPOSITORY,
                     agent=AgentId.TECHNICAL_ADVISOR)
        return {
            "persistence_result": result.model_dump(mode="json"),
            **({"change_persistence_result": change_persistence_result} if change_persistence_result else {}),
            "current_stage": WorkflowStage.REPOSITORY,
            "active_agent": AgentId.TECHNICAL_ADVISOR,
            "status": status,
            "completion_reason": completion_reason,
        }

    def hold_for_unresolved_gaps(state: WorkflowState) -> dict[str, Any]:
        _trace_stage(observability, state, stage=WorkflowStage.ANALYST, agent=AgentId.ANALYST)
        return {"current_stage": WorkflowStage.ANALYST, "status": WorkflowStatus.FAILED}

    # El flujo como tabla: cada paso, su nodo y a dónde sigue. Para agregar un agente se agrega su Paso
    # y se cambia el «siguiente» del paso anterior (ver docs/arquitectura.md, skill «agregar-agente»).
    inicio = Ruta(lambda state: FlowMode(state["mode"]).value, {
        FlowMode.PRE_GROOMING.value: "prepare_pre_grooming",
        FlowMode.POST_GROOMING.value: "prepare_post_grooming",
    })
    ruta_analista = (_siguiente_del_analista, {
        "asesor": "technical_advisor", "negocio": "business_wait", "redactor": "writer",
        "vacios": "hold_for_unresolved_gaps", "alcance": "revision_alcance",
    })
    ruta_asesor = (_siguiente_del_asesor, {
        "negocio": "business_wait", "redactor": "writer", "vacios": "hold_for_unresolved_gaps",
    })
    # Para «continuar» después de una pausa por baja confianza: a dónde iba cada agente.
    ruta_original = {"analyst": ruta_analista, "technical_advisor": ruta_asesor}

    def _con_pausa(ruta: tuple[Callable[[Mapping[str, Any]], str], dict[str, str]]) -> Ruta:
        funcion, destino = ruta
        return Ruta(lambda state: "confianza" if state.get("pausa_confianza") else funcion(state),
                    {**destino, "confianza": "revision_confianza"})

    def _despues_de_confianza(state: Mapping[str, Any]) -> str:
        decision = state.get("decision_confianza") or {}
        nodo = decision.get("nodo")
        if decision.get("decision") == DecisionConfianza.REPETIR.value:
            return nodo
        if decision.get("decision") == DecisionConfianza.MANUAL.value or nodo not in ruta_original:
            return "fin"
        funcion, destino = ruta_original[nodo]
        return destino[funcion(state)]

    lista_paso = [
        # Creación de una HU (pre-grooming)
        Paso("prepare_pre_grooming", prepare_pre_grooming,
             Ruta(lambda state: "analista" if state.get("execute_agents") else "fin",
                  {"analista": "analyst", "fin": FIN}),
             "Valida la solicitud de creación."),
        Paso("analyst", analyst_node, _con_pausa(ruta_analista),
             "Agente Analista: aclara los vacíos del requerimiento; lo que es del sistema lo pasa al Asesor."),
        Paso("technical_advisor", technical_advisor_node, _con_pausa(ruta_asesor),
             "Asesor Técnico: revisa el sistema y agrega sus decisiones a las preguntas para Negocio."),
        Paso("revision_confianza", confidence_review_node, Ruta(_despues_de_confianza, {
            "analyst": "analyst", "technical_advisor": "technical_advisor", "business_wait": "business_wait",
            "writer": "writer", "hold_for_unresolved_gaps": "hold_for_unresolved_gaps", "fin": FIN,
        }), "Pausa: un agente tiene baja confianza; la persona decide continuar, repetir el paso o seguir a mano."),
        Paso("revision_alcance", _limpiar_alerta(scope_review_node), Ruta(
            lambda state: "analista" if state.get("current_stage") == WorkflowStage.ANALYST else "fin",
            {"analista": "analyst", "fin": FIN},
        ), "Pausa: el requerimiento no corresponde al sistema; el Product Owner lo cierra o confirma que sigue."),
        Paso("business_wait", _limpiar_alerta(wait_for_business), Ruta(
            lambda state: "analista" if state.get("current_stage") == WorkflowStage.ANALYST else "redactor",
            {"analista": "analyst", "redactor": "writer"},
        ), "Pausa: Negocio responde en una sola ronda las preguntas del Analista y las decisiones del Asesor."),
        Paso("writer", writer_node, "reviewer",
             "Redactor-Revisor: redacta o corrige la historia."),
        Paso("reviewer", reviewer_node,
             Ruta(lambda state: "corregir" if state.get("review_requires_correction") else "aprobar",
                  {"corregir": "writer", "aprobar": "aprobacion_po"}),
             "Redactor-Revisor: revisa la historia (una ronda de corrección como máximo)."),
        Paso("aprobacion_po", _limpiar_alerta(po_approval_node),
             Ruta(lambda state: state["po_route"], {
                 "analyst": "analyst", "writer": "writer", "technical_advisor": "technical_advisor",
                 "repository": "repositorio", "end": FIN,
             }),
             "Pausa: el Product Owner aprueba, devuelve o rechaza."),
        Paso("repositorio", repository_node, FIN, "Guarda la HU aprobada en el Repositorio de HU."),
        Paso("hold_for_unresolved_gaps", hold_for_unresolved_gaps, FIN,
             "Se detiene si quedan vacíos sin preguntas posibles."),
        # Solicitud de cambio sobre una HU aprobada (post-grooming)
        Paso("prepare_post_grooming", prepare_post_grooming,
             Ruta(lambda state: "gestor" if state.get("execute_agents") else "fin",
                  {"gestor": "change_manager", "fin": FIN}),
             "Valida la solicitud de cambio."),
        Paso("change_manager", change_manager_node, "human_change_decision",
             "Gestor de Cambios: compara con la HU aprobada y recomienda."),
        Paso("human_change_decision", _limpiar_alerta(human_change_decision_node),
             Ruta(lambda state: state["change_route"],
                  {"apply": "apply_change_decision", "analyze": "analyst", "end": FIN}),
             "Pausa: el Product Owner decide sobre el cambio."),
        Paso("apply_change_decision", apply_change_decision_node,
             Ruta(lambda state: state["change_route"], {"analyze": "analyst", "end": FIN}),
             "Aplica la decisión y, si corresponde, vuelve a analizar."),
    ]
    lista_paso = [dataclasses.replace(paso, nodo=_con_sistema_de_la_hu(paso.nodo)) for paso in lista_paso]
    return construir_flujo(WorkflowState, inicio, lista_paso, checkpointer=checkpointer or InMemorySaver())


def _con_sistema_de_la_hu(nodo: Callable[..., Any]) -> Callable[..., Any]:
    """Cada paso corre con el sistema de la HU fijado: las herramientas MCP de sus agentes buscan solo en él."""
    if inspect.iscoroutinefunction(nodo):
        @functools.wraps(nodo)
        async def asincrono(state: WorkflowState, *args: Any, **kwargs: Any) -> Any:
            with con_sistema(state.get("sistema_id")):
                return await nodo(state, *args, **kwargs)
        return asincrono

    @functools.wraps(nodo)
    def sincrono(state: WorkflowState, *args: Any, **kwargs: Any) -> Any:
        with con_sistema(state.get("sistema_id")):
            return nodo(state, *args, **kwargs)
    return sincrono


_ESTADO_GUARDADO = {
    WorkflowStatus.INTERRUPTED: "esperando",
    WorkflowStatus.COMPLETED: "completado",
    WorkflowStatus.CANCELLED: "cancelado",
    WorkflowStatus.FAILED: "fallido",
    WorkflowStatus.RUNNING: "en_ejecucion",
    WorkflowStatus.READY: "en_ejecucion",
}


class WorkflowRuntime:
    """Own graph checkpoints, Analyst conversations, and private thread IDs.

    Con ``persistencia`` (el Repositorio en la aplicación real) cada flujo se guarda en la base de datos al
    detenerse para esperar a una persona o al fallar, y se recupera si el proceso se reinició. Sin ella
    (pruebas), los flujos viven solo en memoria.
    """

    def __init__(
        self,
        observability: Observability | None = None,
        *,
        analyst: AnalystNode | None = None,
        draft: DraftNode | None = None,
        review: ReviewNode | None = None,
        advisor: TechnicalAdvisorNode | None = None,
        change_manager: ChangeManagerNode | None = None,
        repository: Any | None = None,
        knowledge_retriever: Any | None = None,
        persistencia: Any | None = None,
        buscador_hu_parecida: Callable[[str, Iterable[str]], Mapping[str, Any] | None] | None = None,
        preparar_codigo: Callable[[str], Any] | None = None,
    ) -> None:
        self.observability = observability or Observability()
        self._checkpointer = InMemorySaver(
            serde=JsonPlusSerializer(allowed_msgpack_modules=[
                ("agentes.analista.core.workflow_models", "WorkflowStage"),
                ("agentes.analista.core.workflow_models", "WorkflowStatus"),
                ("agentes.analista.core.agent_registry", "AgentId"),
            ])
        )
        self._threads: dict[UUID, str] = {}
        self._conversation_ids: dict[UUID, UUID] = {}
        self._meta: dict[UUID, dict[str, Any]] = {}
        self._persistencia = persistencia
        self._injected_analyst = analyst
        prompt = load_prompt()
        self._analyst_store = ConversationStore(
            prompt_version=prompt.version,
            prompt_hash=prompt.sha256,
            ttl_seconds=1800,
            max_conversations=32,
        )
        self._graph = build_workflow_graph(
            checkpointer=self._checkpointer,
            observability=self.observability,
            analyst=self._run_analyst if analyst is None else analyst,
            draft=draft,
            review=review,
            advisor=advisor,
            change_manager=change_manager,
            repository=repository,
            knowledge_retriever=knowledge_retriever,
            buscador_hu_parecida=buscador_hu_parecida,
            preparar_codigo=preparar_codigo,
        )

    @property
    def active_thread_count(self) -> int:
        return len(self._threads)

    @property
    def persiste(self) -> bool:
        return self._persistencia is not None

    def _thread_config(self, workflow_id: UUID) -> dict[str, Any]:
        return {"configurable": {"thread_id": self._threads[workflow_id]}}

    def _register(self, request: WorkflowCreateRequest | None = None) -> UUID:
        workflow_id = uuid4()
        thread_id = uuid4().hex
        self._threads[workflow_id] = thread_id
        titulo = (request.titulo if request else None) or (
            (request.requirement or request.change_request or "") if request else ""
        )
        self._meta[workflow_id] = {
            "titulo": " ".join(titulo.split())[:200] or "Sin título",
            "creado_por": request.creado_por if request else None,
            "creado_por_usuario": request.creado_por_usuario if request else None,
            "formulario": dict(request.formulario or {}) if request else {},
            "sistema_id": request.sistema_id if request else None,
            "borrador": {},
            "estado": "en_ejecucion",
            "creado_en": None,
            "actualizado_en": None,
            # La HU a la que se carga el consumo del modelo: la aprobada en un cambio; si no, el propio flujo,
            # que al aprobarse pasa a ser el id de la HU.
            "historia_id": (request.approved_story_id if request else None) or str(workflow_id),
            "modo": MODO_CAMBIO if request and request.approved_story_id else MODO_CREACION,
        }
        return workflow_id

    def _forget(self, workflow_id: UUID) -> None:
        thread_id = self._threads.pop(workflow_id, None)
        self._meta.pop(workflow_id, None)
        if thread_id is not None:
            self._checkpointer.delete_thread(thread_id)

    # --- Guardar y recuperar ------------------------------------------------
    def _persistir(self, workflow_id: UUID, *, error: bool = False) -> None:
        """Guarda el último punto de control y el estado del flujo. Un fallo aquí no detiene el flujo."""
        if self._persistencia is None or workflow_id not in self._threads:
            return
        from agentes.analista.core.workflow_persistencia import exportar_hilo

        try:
            thread_id = self._threads[workflow_id]
            punto = exportar_hilo(self._checkpointer, thread_id)
            if punto is None:
                return
            snapshot = self._graph.get_state(self._thread_config(workflow_id))
            values = snapshot.values
            pendiente = self._pending_interrupt_from(snapshot)
            if pendiente is not None:
                # Sigue esperando a una persona (por ejemplo, la respuesta enviada no era válida).
                estado = "esperando"
            elif error:
                estado = "error"
            else:
                estado = _ESTADO_GUARDADO.get(WorkflowStatus(values.get("status", "running")), "en_ejecucion")
            meta = self._meta.setdefault(workflow_id, {})
            meta["estado"] = estado
            self._persistencia.guardar_workflow({
                "id": str(workflow_id), "hilo": thread_id, "modo": str(values.get("mode", "pre_grooming")),
                "titulo": meta.get("titulo"), "creado_por": meta.get("creado_por"),
                "creado_por_usuario": meta.get("creado_por_usuario"),
                "estado": estado, "etapa": str(values.get("current_stage", "analista")),
                "espera": pendiente["payload"].get("kind") if pendiente else None,
                "formulario": meta.get("formulario") or {}, "punto_control": punto,
                "sistema_id": values.get("sistema_id") or meta.get("sistema_id"),
                # En una solicitud de cambio, la HU aprobada: desde ella se retoma la solicitud.
                "historia_id": values.get("approved_story_id"),
            })
        except Exception as exc:
            logger.warning("No se pudo guardar el flujo %s: %s", workflow_id, type(exc).__name__)

    def _recuperar(self, workflow_id: UUID) -> bool:
        """Carga en memoria un flujo guardado (por ejemplo, después de que el servicio se reinició)."""
        if self._persistencia is None:
            return False
        from agentes.analista.core.workflow_persistencia import importar_hilo

        try:
            registro = self._persistencia.obtener_workflow(str(workflow_id))
        except Exception as exc:
            logger.warning("No se pudo leer el flujo guardado %s: %s", workflow_id, type(exc).__name__)
            raise WorkflowDependencyError("No fue posible leer el flujo guardado.") from exc
        if not registro or not registro.get("punto_control"):
            return False
        importar_hilo(self._checkpointer, registro["hilo"], registro["punto_control"])
        self._threads[workflow_id] = registro["hilo"]
        self._meta[workflow_id] = {
            "titulo": registro.get("titulo"), "creado_por": registro.get("creado_por"),
            "creado_por_usuario": registro.get("creado_por_usuario"),
            "formulario": registro.get("formulario") or {}, "borrador": registro.get("borrador") or {},
            "estado": registro.get("estado"), "creado_en": registro.get("creado_en"),
            "actualizado_en": registro.get("actualizado_en"),
        }
        try:
            aprobada = self._graph.get_state(self._thread_config(workflow_id)).values.get("approved_story_id")
        except Exception as exc:
            logger.warning("No se pudo leer la HU del flujo %s: %s", workflow_id, type(exc).__name__)
            aprobada = None
        self._meta[workflow_id]["historia_id"] = aprobada or str(workflow_id)
        self._meta[workflow_id]["modo"] = MODO_CAMBIO if aprobada else MODO_CREACION
        return True

    def metadatos(self, workflow_id: UUID | str) -> dict[str, Any]:
        """Datos para retomar el flujo: título, quién lo inició, formulario, respuestas sin enviar y estado."""
        identifier = self._resolve_workflow_id(workflow_id)
        meta = dict(self._meta.get(identifier, {}))
        meta["reintentable"] = meta.get("estado") == "error" and self._puede_reintentar(identifier)
        return meta

    def resumen_activo(self, workflow_id: UUID | str) -> dict[str, Any] | None:
        """Un flujo en memoria con agentes trabajando, en la forma de ``listar`` (para la lista «En proceso»)."""
        try:
            identifier = self._resolve_workflow_id(workflow_id)
        except WorkflowNotFoundError:
            return None
        meta = self._meta.get(identifier, {})
        try:
            valores = self._graph.get_state(self._thread_config(identifier)).values
        except Exception as exc:
            logger.info("Sin estado para el resumen del flujo %s: %s", identifier, type(exc).__name__)
            valores = {}
        ahora = datetime.now(UTC).isoformat(timespec="milliseconds")
        return {
            "id": str(identifier), "modo": str(valores.get("mode", "pre_grooming")), "titulo": meta.get("titulo") or "Sin título",
            "creado_por": meta.get("creado_por"), "creado_por_usuario": meta.get("creado_por_usuario"),
            "estado": "trabajando", "etapa": str(valores.get("current_stage", "analista")), "espera": None,
            "creado_en": meta.get("creado_en") or ahora, "actualizado_en": ahora,
            "historia_id": valores.get("approved_story_id"),
        }

    def listar(self) -> list[dict[str, Any]]:
        if self._persistencia is None:
            return []
        lista = self._persistencia.listar_workflow()
        for item in lista:
            if item.get("modo") == FlowMode.POST_GROOMING.value and not item.get("historia_id"):
                item["historia_id"] = self._completar_historia(item["id"])
        return lista

    def _completar_historia(self, workflow_id: str) -> str | None:
        """Una solicitud de cambio guardada antes de existir la columna historia_id: se lee su HU aprobada del
        punto de control y se vuelve a guardar con ella (una sola vez)."""
        try:
            identifier = UUID(str(workflow_id))
            if identifier not in self._threads and not self._recuperar(identifier):
                return None
            aprobada = self._graph.get_state(self._thread_config(identifier)).values.get("approved_story_id")
            if aprobada:
                self._persistir(identifier)
            return aprobada
        except Exception as exc:
            logger.warning("No se pudo completar la HU del flujo %s: %s", workflow_id, type(exc).__name__)
            return None

    def guardar_borrador(self, workflow_id: UUID | str, respuestas: Mapping[str, str]) -> None:
        identifier = self._resolve_workflow_id(workflow_id)
        borrador = {str(key): str(value) for key, value in respuestas.items()}
        self._meta.setdefault(identifier, {})["borrador"] = borrador
        if self._persistencia is not None:
            self._persistencia.guardar_borrador_workflow(str(identifier), borrador)

    def descartar(self, workflow_id: UUID | str) -> None:
        identifier = self._resolve_workflow_id(workflow_id)
        self._forget(identifier)
        if self._persistencia is not None:
            self._persistencia.eliminar_workflow(str(identifier))

    def _puede_reintentar(self, workflow_id: UUID) -> bool:
        snapshot = self._graph.get_state(self._thread_config(workflow_id))
        return bool(snapshot.next) and self._pending_interrupt_from(snapshot) is None

    async def reintentar(self, workflow_id: UUID | str) -> WorkflowSnapshot:
        """Vuelve a ejecutar el paso que falló, desde el último punto guardado."""
        identifier = self._resolve_workflow_id(workflow_id)
        if not self._puede_reintentar(identifier):
            raise WorkflowNotInterruptedError("El flujo no tiene un paso pendiente para reintentar.")
        return await self._ejecutar(identifier, None)

    async def _ejecutar(self, workflow_id: UUID, entrada: Any) -> WorkflowSnapshot:
        """Ejecuta el grafo y guarda el resultado; si falla, lo guarda como error para poder reintentar."""
        meta = self._meta.get(workflow_id, {})
        try:
            # Todo lo que consuman los agentes en esta ejecución queda asociado al flujo y a su HU.
            with contexto_consumo(
                workflow_id=str(workflow_id), historia_id=meta.get("historia_id") or str(workflow_id),
                titulo=meta.get("titulo"), modo=meta.get("modo") or MODO_CREACION,
            ):
                result = await self._graph.ainvoke(entrada, config=self._thread_config(workflow_id))
        except Exception as exc:
            await asyncio.to_thread(self._persistir, workflow_id, error=True)
            if es_fallo_de_agente(exc):
                await asyncio.to_thread(self._avisar_fallo, workflow_id, exc)
            raise
        await asyncio.to_thread(self._persistir, workflow_id)
        await asyncio.to_thread(self._cerrar_aviso_fallo, workflow_id)
        return _public_snapshot(result)

    # --- Aviso de «lista para continuar» (agentes en segundo plano) -------------
    _TEXTO_LISTA = {
        "business_answers": "Las preguntas para Negocio están listas para responder.",
        "product_owner_approval": "La historia está lista y espera la aprobación del Product Owner.",
        "change_decision": "La recomendación del Gestor de Cambios está lista para decidir.",
        "baja_confianza": "Un agente tiene baja confianza y espera su decisión antes de continuar.",
        "fuera_de_alcance": "El Analista indica que el requerimiento no corresponde al sistema: decida si se cierra.",
    }

    def avisar_lista(self, workflow_id: UUID) -> None:
        """Los agentes terminaron y nadie estaba mirando: se avisa a quien creó la historia qué sigue."""
        meta = self._meta.get(workflow_id, {})
        creador = meta.get("creado_por_usuario")
        repositorio = self._persistencia
        if not creador or repositorio is None or not hasattr(repositorio, "registrar_aviso"):
            return
        try:
            pendiente = self.pending_interrupt(workflow_id)
            texto = self._TEXTO_LISTA.get((pendiente or {}).get("payload", {}).get("kind") or "")
            if texto is None:
                return
            repositorio.cerrar_aviso_flujo(workflow_id=str(workflow_id), tipo=TIPO_AVISO_LISTA)
            repositorio.registrar_aviso(usuario_id=creador, tipo=TIPO_AVISO_LISTA,
                                        titulo=meta.get("titulo") or "Sin título", workflow_id=str(workflow_id),
                                        detalle=texto)
        except Exception as fallo:
            logger.warning("No se pudo avisar que el flujo %s está listo: %s", workflow_id, type(fallo).__name__)

    def cerrar_aviso_lista(self, workflow_id: UUID) -> None:
        """La persona abrió el flujo: el aviso «lista para continuar» ya cumplió."""
        repositorio = self._persistencia
        if repositorio is None or not hasattr(repositorio, "cerrar_aviso_flujo"):
            return
        try:
            repositorio.cerrar_aviso_flujo(workflow_id=str(workflow_id), tipo=TIPO_AVISO_LISTA)
        except Exception as fallo:
            logger.warning("No se pudo cerrar el aviso del flujo %s: %s", workflow_id, type(fallo).__name__)

    # --- Aviso de fallo a quien creó la historia ------------------------------
    def _avisar_fallo(self, workflow_id: UUID, exc: BaseException) -> None:
        """Avisa en Notificaciones que un agente no pudo terminar. No se repite si ya hay uno sin leer."""
        meta = self._meta.get(workflow_id, {})
        creador = meta.get("creado_por_usuario")
        repositorio = self._persistencia
        if not creador or repositorio is None or not hasattr(repositorio, "registrar_aviso"):
            return
        try:
            if repositorio.hay_aviso_sin_leer(usuario_id=creador, tipo=TIPO_AVISO_FALLO, workflow_id=str(workflow_id)):
                return
            try:
                valores = dict(self._graph.get_state(self._thread_config(workflow_id)).values)
            except Exception as leer:
                logger.info("Sin estado para el aviso de fallo %s: %s", workflow_id, type(leer).__name__)
                valores = {}
            repositorio.registrar_aviso(
                usuario_id=creador, tipo=TIPO_AVISO_FALLO, titulo=meta.get("titulo") or "Sin título",
                workflow_id=str(workflow_id), detalle=detalle_fallo(exc, agente=agente_del_error(exc, valores)),
            )
        except Exception as fallo:
            logger.warning("No se pudo avisar el fallo del flujo %s: %s", workflow_id, type(fallo).__name__)

    def _cerrar_aviso_fallo(self, workflow_id: UUID) -> None:
        """El flujo volvió a avanzar: el aviso de fallo pendiente queda leído."""
        repositorio = self._persistencia
        if repositorio is None or not hasattr(repositorio, "cerrar_aviso_flujo"):
            return
        try:
            repositorio.cerrar_aviso_flujo(workflow_id=str(workflow_id), tipo=TIPO_AVISO_FALLO)
        except Exception as fallo:
            logger.warning("No se pudo cerrar el aviso de fallo del flujo %s: %s", workflow_id, type(fallo).__name__)

    # --- Ciclo de vida --------------------------------------------------------
    def start(self, request: WorkflowCreateRequest) -> WorkflowSnapshot:
        """Validate and checkpoint the selected initial role without executing agents."""
        request = WorkflowCreateRequest.model_validate(request)
        workflow_id = self._register(request)
        try:
            state = request.to_graph_state(workflow_id)
            state["execute_agents"] = False
            result = self._graph.invoke(state, config=self._thread_config(workflow_id))
            return _public_snapshot(result)
        except Exception:
            self._forget(workflow_id)
            raise

    async def execute(self, request: WorkflowCreateRequest) -> WorkflowSnapshot:
        """Run pre-grooming through Analyst, Business interrupt, and writer/reviewer nodes."""
        workflow_id, state = await self.preparar(request)
        return await self.ejecutar_preparado(workflow_id, state)

    async def preparar(self, request: WorkflowCreateRequest) -> tuple[UUID, WorkflowState]:
        """Registra el flujo y deja listo su estado inicial, sin ejecutar agentes (rápido: para responder 202)."""
        request = WorkflowCreateRequest.model_validate(request)
        workflow_id = self._register(request)
        try:
            if self._injected_analyst is None and request.mode == FlowMode.PRE_GROOMING:
                conversation = await self._analyst_store.create()
                self._conversation_ids[workflow_id] = conversation.conversation_id
            state = request.to_graph_state(workflow_id)
            state["execute_agents"] = True
            return workflow_id, state
        except Exception:
            self._forget(workflow_id)
            raise

    async def ejecutar_preparado(self, workflow_id: UUID, state: WorkflowState) -> WorkflowSnapshot:
        """Ejecuta un flujo preparado; si falla sin haber guardado nada, se olvida como antes."""
        try:
            return await self._ejecutar(workflow_id, state)
        except Exception:
            if self._persistencia is not None and self._graph.get_state(self._thread_config(workflow_id)).values:
                # Queda guardado como error: se puede reintentar desde la lista de HU en proceso.
                raise
            if self._injected_analyst is None:
                conversation_id_forget = self._conversation_ids.pop(workflow_id, None)
                if conversation_id_forget is not None:
                    await self._analyst_store.delete(conversation_id_forget)
            self._forget(workflow_id)
            raise

    async def _analyst_conversation(self, workflow_id: UUID, state: WorkflowState) -> UUID:
        """La conversación del Analista para este flujo; si expiró o el proceso se reinició, se restaura."""
        conversation_id = self._conversation_ids.get(workflow_id)
        if conversation_id is not None:
            try:
                await self._analyst_store.get(conversation_id)
                return conversation_id
            except StoreError:
                logger.info("La conversación del Analista expiró; se restaura desde el flujo guardado.")
        conversation = await self._analyst_store.create()
        conversation_id = conversation.conversation_id
        self._conversation_ids[workflow_id] = conversation_id
        previous = state.get("analyst_response")
        if previous:
            await self._analyst_store.restaurar(
                conversation_id, state.get("requirement_input") or "", AgentTurnResponse.model_validate(previous),
            )
        return conversation_id

    async def _run_analyst(self, state: WorkflowState) -> AgentTurnResponse:
        from agentes.equipo.analista.analista_service import run_turn

        workflow_id = UUID(state["workflow_id"])
        conversation_id = await self._analyst_conversation(workflow_id, state)
        answers = state.get("latest_business_answers", [])
        if answers:
            # Se envía la pregunta junto con su respuesta: el modelo no debe adivinar a qué id corresponde.
            message = "Respuestas de Negocio a las preguntas pendientes (ya quedan respondidas):\n" + "\n".join(
                f"- Pregunta (id: {item['question_id']}): {item.get('question', item['question_id'])}\n"
                f"  Respuesta: {item['answer']}"
                for item in answers
            ) + (
                "\nActualiza el análisis con estas respuestas. No vuelvas a preguntar lo que ya está respondido. "
                "Si un punto de faltante, supuesta o ambigua quedó resuelto por una respuesta, muévelo a conocida "
                "o enlázalo en `vinculos` con el id de esa pregunta."
            )
        else:
            message = state["requirement_input"] or ""
        lista_decision = [item for item in state.get("impact_decisions", []) if item.get("pregunta")]
        if lista_decision:
            # Negocio respondió las decisiones del Asesor en la misma ronda: el Analista no las vuelve a preguntar.
            message += "\nDecisiones que Negocio ya tomó sobre el impacto en otras funciones (resueltas):\n" + "\n".join(
                f"- Decisión: {item['pregunta']}\n  Respuesta: {item.get('respuesta', '')}" for item in lista_decision
            ) + "\nNo vuelvas a preguntar estos temas: si un punto quedó resuelto por una decisión, muévelo a conocida."
        if state.get("po_feedback"):
            message += "\nInstrucción de devolución del Product Owner:\n" + state["po_feedback"]
        if state.get("alcance_confirmado") and not answers:
            message += ("\nEl Product Owner confirmó que este requerimiento sí corresponde al sistema: analízalo "
                        "normalmente y no lo marques fuera de alcance.")
        request = SendMessageRequest(request_id=uuid4(), message=message[:4000])
        return await run_turn(
            self._analyst_store, conversation_id, request, observability=self.observability,
            respondidas={str(item["question_id"]) for item in answers},
            decision_tomada=[item["pregunta"] for item in lista_decision],
            # Solo cuando el PO lo confirmó (las versiones de prueba de run_turn no reciben este argumento).
            **({"alcance_confirmado": True} if state.get("alcance_confirmado") else {}),
        )

    async def resume(
        self,
        workflow_id: UUID | str,
        answers: BusinessAnswerSubmission | POApprovalSubmission | Mapping[str, Any],
    ) -> WorkflowSnapshot:
        """Resume a human interrupt on its existing thread checkpoint."""
        identifier = self._resolve_workflow_id(workflow_id)
        current = self._graph.get_state(self._thread_config(identifier))
        if not any(getattr(task, "interrupts", ()) for task in current.tasks):
            raise WorkflowNotInterruptedError("El workflow no está esperando una decisión humana.")
        current_stage = current.values.get("current_stage")
        if current_stage == WorkflowStage.PO_APPROVAL:
            submission = POApprovalSubmission.model_validate(answers)
        elif current_stage == WorkflowStage.CONFIDENCE_REVIEW:
            submission = ConfianzaDecisionSubmission.model_validate(answers)
        elif current_stage == WorkflowStage.OUT_OF_SCOPE:
            submission = AlcanceDecisionSubmission.model_validate(answers)
        elif current_stage == WorkflowStage.HUMAN_DECISION:
            submission = ChangeDecisionSubmission.model_validate(answers)
        else:
            submission = BusinessAnswerSubmission.model_validate(answers)
            # Se valida antes de reanudar: una respuesta rechazada no debe quedar registrada en el punto de control.
            pendiente = {
                str(item.get("question_id"))
                for task in current.tasks for pausa in getattr(task, "interrupts", ())
                for item in (getattr(pausa, "value", None) or {}).get("questions", [])
            }
            if not {item.question_id for item in submission.answers} <= pendiente:
                raise ValueError("La respuesta incluye preguntas que no están pendientes en este workflow.")
        # Lo que estaba escrito sin enviar ya se envió.
        self._meta.setdefault(identifier, {})["borrador"] = {}
        if self._persistencia is not None:
            try:
                await asyncio.to_thread(self._persistencia.guardar_borrador_workflow, str(identifier), {})
            except Exception as exc:
                logger.warning("No se pudo limpiar el borrador del flujo: %s", type(exc).__name__)
        return await self._ejecutar(identifier, Command(resume=submission.model_dump(mode="json")))

    def _resolve_workflow_id(self, workflow_id: UUID | str) -> UUID:
        try:
            identifier = workflow_id if isinstance(workflow_id, UUID) else UUID(str(workflow_id))
        except ValueError as exc:
            raise WorkflowNotFoundError("El workflow no existe.") from exc
        if identifier in self._threads or self._recuperar(identifier):
            return identifier
        raise WorkflowNotFoundError("El workflow no existe o no se guardó.")

    def get(self, workflow_id: UUID | str) -> WorkflowSnapshot:
        """Read the latest safe checkpoint, from memory or from the saved workflow."""
        identifier = self._resolve_workflow_id(workflow_id)
        snapshot = self._graph.get_state(self._thread_config(identifier))
        if not snapshot.values:
            raise WorkflowNotFoundError("El workflow no existe en este proceso.")
        return _public_snapshot(snapshot.values)

    @staticmethod
    def _pending_interrupt_from(snapshot: Any) -> dict[str, Any] | None:
        for task in snapshot.tasks:
            for item in getattr(task, "interrupts", ()):
                value = getattr(item, "value", None)
                interrupt_id = getattr(item, "id", None)
                if isinstance(value, Mapping) and isinstance(value.get("kind"), str) and interrupt_id:
                    return {"interrupt_id": str(interrupt_id), "payload": dict(value)}
        return None

    def pending_interrupt(self, workflow_id: UUID | str) -> dict[str, Any] | None:
        """Return the active LangGraph interrupt identifier and its bounded public payload."""
        identifier = self._resolve_workflow_id(workflow_id)
        snapshot = self._graph.get_state(self._thread_config(identifier))
        if not snapshot.values:
            raise WorkflowNotFoundError("El workflow no existe en este proceso.")
        return self._pending_interrupt_from(snapshot)
