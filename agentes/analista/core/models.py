"""Public REST contracts and private conversation records for the Analyst."""
from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, UUID4, field_validator, model_validator



# Escalado por baja confianza (ver agentes/analista/core/confianza.py): lo que se le pide a cada agente.
DESCRIPCION_CONFIANZA = (
    "Qué tan seguro estás, de 0 a 1, de que tu salida se apoya en la evidencia recibida y no en suposiciones. "
    "1 = todo está respaldado; 0,5 = falta información importante. Sé honesto: una confianza baja no es un "
    "error, hace que una persona revise antes de continuar."
)
DESCRIPCION_MOTIVO = (
    "En una o dos oraciones, en lenguaje de negocio: qué te falta o qué no pudiste confirmar. Vacío si la "
    "confianza es alta."
)


def campo_confianza() -> Any:
    return Field(default=None, ge=0, le=1, description=DESCRIPCION_CONFIANZA)


def campo_motivo_confianza() -> Any:
    return Field(default=None, max_length=400, description=DESCRIPCION_MOTIVO)


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class HealthStatus(StrEnum):
    READY = "ready"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"


class CheckStatus(StrEnum):
    OK = "ok"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"
    DISABLED = "disabled"


class ConversationStatus(StrEnum):
    ACTIVE = "activa"
    PROCESSING = "procesando"
    REPLACED = "reemplazada"
    DELETED = "eliminada"
    EXPIRED = "expirada"


class TurnStatus(StrEnum):
    SENT = "enviado"
    PROCESSING = "procesando"
    COMPLETED = "completado"
    FAILED = "fallido"
    CANCELLED = "cancelado"
    EXPIRED = "expirado"
    DISCARDED = "descartado"


class QuestionCategory(StrEnum):
    BUSINESS_RULES = "Reglas de negocio"
    REQUIRED_DATA = "Datos requeridos"
    VALIDATIONS = "Validaciones"
    EXCEPTIONS = "Excepciones"
    EXPECTED_BEHAVIOR = "Comportamiento esperado"


class QuestionState(StrEnum):
    PENDING = "pendiente"
    ANSWERED = "respondida"


class ToolName(StrEnum):
    GLOSSARY = "consultar_glosario"
    SYSTEM_RULES = "consultar_reglas_sistema"
    SIMILAR_STORIES = "buscar_hu_similares"
    STANDARDS = "consultar_estandares"
    EMPTY_CHECKLIST = "aplicar_checklist_vacios"


class ToolStatus(StrEnum):
    OK = "ok"
    ERROR = "error"
    TIMEOUT = "timeout"
    SKIPPED = "skipped"


class ErrorCode(StrEnum):
    INVALID_REQUEST = "INVALID_REQUEST"
    MESSAGE_EMPTY = "MESSAGE_EMPTY"
    MESSAGE_TOO_LONG = "MESSAGE_TOO_LONG"
    CONVERSATION_NOT_FOUND = "CONVERSATION_NOT_FOUND"
    REPOSITORY_NOT_FOUND = "REPOSITORY_NOT_FOUND"
    TURN_IN_PROGRESS = "TURN_IN_PROGRESS"
    TURN_CANCELLED = "TURN_CANCELLED"
    TURN_INVALIDATED = "TURN_INVALIDATED"
    REQUEST_ID_CONFLICT = "REQUEST_ID_CONFLICT"
    AGENT_OUTPUT_INVALID = "AGENT_OUTPUT_INVALID"
    MODEL_SERVICE_UNAVAILABLE = "MODEL_SERVICE_UNAVAILABLE"
    MODEL_AUTH_FAILED = "MODEL_AUTH_FAILED"
    MODEL_RATE_LIMITED = "MODEL_RATE_LIMITED"
    MODEL_INCOMPATIBLE = "MODEL_INCOMPATIBLE"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    MCP_UNAVAILABLE = "MCP_UNAVAILABLE"
    PROMPT_INVALID = "PROMPT_INVALID"
    PROMPT_RESTART_REQUIRED = "PROMPT_RESTART_REQUIRED"
    TURN_TIMEOUT = "TURN_TIMEOUT"
    CAPACITY_EXCEEDED = "CAPACITY_EXCEEDED"
    WORKFLOW_NOT_FOUND = "WORKFLOW_NOT_FOUND"
    WORKFLOW_NOT_WAITING = "WORKFLOW_NOT_WAITING"
    WORKFLOW_TIMEOUT = "WORKFLOW_TIMEOUT"
    DEPENDENCY_UNAVAILABLE = "DEPENDENCY_UNAVAILABLE"
    CONTRACT_INVALID = "CONTRACT_INVALID"
    SESION_REQUERIDA = "SESION_REQUERIDA"
    PERMISO_DENEGADO = "PERMISO_DENEGADO"
    INVALID_INPUT = "INVALID_INPUT"
    PRESUPUESTO_AGOTADO = "PRESUPUESTO_AGOTADO"
    # El filtro de contenido de Azure bloqueó el texto (por ejemplo, instrucciones para cambiar a los agentes).
    CONTENIDO_BLOQUEADO = "CONTENIDO_BLOQUEADO"
    # Documentos de la HU (agentes/documentos).
    HU_FIRMADA = "HU_FIRMADA"
    DOCUMENTO_INVALIDO = "DOCUMENTO_INVALIDO"
    DOCUMENTO_DEMASIADO_GRANDE = "DOCUMENTO_DEMASIADO_GRANDE"
    DOCUMENTO_DUPLICADO = "DOCUMENTO_DUPLICADO"
    DOCUMENTO_NO_ENCONTRADO = "DOCUMENTO_NO_ENCONTRADO"
    ALMACENAMIENTO_NO_CONFIGURADO = "ALMACENAMIENTO_NO_CONFIGURADO"
    ALMACENAMIENTO_NO_DISPONIBLE = "ALMACENAMIENTO_NO_DISPONIBLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class EvaluationMetric(StrEnum):
    M1_GAPS = "M1_vacios"
    M2_QUESTIONS = "M2_preguntas_utiles"
    M3_TIME = "M3_tiempo"
    M4_SATISFACTION = "M4_satisfaccion"
    M5_INVENTIONS = "M5_invenciones"


class EvaluationStatus(StrEnum):
    NOT_MEASURED = "NOT_MEASURED"
    MEASURED = "MEASURED"
    PARTIAL = "PARTIAL"


class Analysis(ContractModel):
    conocida: list[str] = Field(max_length=100)
    faltante: list[str] = Field(max_length=100)
    supuesta: list[str] = Field(max_length=100)
    ambigua: list[str] = Field(max_length=100)

    @field_validator("conocida", "faltante", "supuesta", "ambigua")
    @classmethod
    def validate_items(cls, items: list[str]) -> list[str]:
        for item in items:
            if not item.strip():
                raise ValueError("Los elementos del análisis no pueden estar vacíos")
            if not 1 <= len(item) <= 1000:
                raise ValueError("Cada elemento del análisis debe tener entre 1 y 1.000 caracteres")
        return items


class Question(ContractModel):
    question_id: str = Field(min_length=1, max_length=80)
    categoria: QuestionCategory
    pregunta: str = Field(min_length=1, max_length=500)
    estado: QuestionState
    created_turn_id: UUID4 | None = None
    updated_turn_id: UUID4 | None = None

    @field_validator("pregunta")
    @classmethod
    def validate_question(cls, value: str) -> str:
        if not value.strip() or len(value) > 500:
            raise ValueError("La pregunta no puede estar vacía")
        return value


class SourceConsultation(ContractModel):
    nombre: ToolName
    resultados: int = Field(ge=0)
    duracion_ms: int = Field(ge=0)


class ToolExecution(ContractModel):
    tool_name: ToolName
    status: ToolStatus
    result_count: int | None = Field(default=None, ge=0)
    duration_ms: int = Field(ge=0)
    error_code: str | None = Field(default=None, min_length=1, max_length=80)
    result_digest: str | None = Field(default=None, min_length=1, max_length=64)

    @model_validator(mode="after")
    def validate_execution(self) -> "ToolExecution":
        if self.status == ToolStatus.OK and self.result_count is None:
            raise ValueError("Una ejecución exitosa requiere result_count, incluso si es cero")
        if self.status != ToolStatus.OK and self.result_count is not None:
            raise ValueError("Una ejecución fallida no puede declarar cantidad de resultados")
        if self.status == ToolStatus.OK and self.error_code is not None:
            raise ValueError("Una ejecución exitosa no puede declarar error_code")
        return self


class ConsultaRealizada(ContractModel):
    herramienta: str = Field(min_length=1, max_length=60)
    consulta: str = Field(min_length=1, max_length=500)


class PasoPlan(ContractModel):
    """Lo que el agente decidió consultar en una ronda (autonomía visible para la persona analista)."""

    ronda: int = Field(ge=1, le=3)
    origen: Literal["modelo", "predeterminado"]
    razonamiento: str = Field(default="", max_length=800)
    consultas: list[ConsultaRealizada] = Field(default_factory=list, max_length=6)
    asesor_consultado: bool = False


class HuParecida(ContractModel):
    """HU del mismo sistema muy parecida al requerimiento (aprobada o en proceso): se avisa en el Paso 2."""

    id: str = Field(min_length=1, max_length=60)
    codigo: str | None = Field(default=None, max_length=60)
    titulo: str = Field(min_length=1, max_length=200)
    similitud: float = Field(ge=0, le=1)
    estado: Literal["aprobada", "en_proceso"] = "aprobada"


class AgentTurnResponse(ContractModel):
    conversation_id: UUID4
    request_id: UUID4
    turn_id: UUID4
    estado: Literal["completado"]
    respuesta_markdown: str = Field(min_length=1, max_length=50_000)
    analisis: Analysis
    preguntas: list[Question] = Field(max_length=50)
    fuentes_consultadas: list[SourceConsultation] = Field(max_length=4)
    listo_para_redactor: bool
    beneficios: list[str] = Field(default_factory=list, max_length=5)
    limitaciones: list[str] = Field(max_length=10)
    duracion_ms: int = Field(ge=0)
    prompt_version: str = Field(min_length=1, max_length=40)
    plan_agente: list[PasoPlan] = Field(default_factory=list, max_length=3)
    # Vacíos que no se le vuelven a preguntar a Negocio: el PO los valida al aprobar la HU.
    supuesto_validar_po: list[str] = Field(default_factory=list, max_length=50)
    # Temas que verifica el Asesor Técnico en el código; no son preguntas para Negocio.
    para_asesor: list[str] = Field(default_factory=list, max_length=20)
    # Datos de planificación que no son parte de la HU: no se preguntan, quedan como nota de la HU.
    nota_planificacion: list[str] = Field(default_factory=list, max_length=10)
    # El requerimiento no corresponde al sistema: no se redacta la HU; el PO decide si se cierra.
    fuera_de_alcance: bool = False
    motivo_fuera_de_alcance: str | None = Field(default=None, max_length=500)
    # Pedidos que no pueden ir en una HU (datos personales reales, secretos): se avisan, no se preguntan.
    aviso_seguridad: list[str] = Field(default_factory=list, max_length=10)
    # Ya existe una HU aprobada casi igual (la busca el backend, no el modelo): solo se avisa.
    hu_parecida: HuParecida | None = None
    # Escalado por baja confianza: lo que declaró el Analista (None si no lo informó).
    confianza: float | None = campo_confianza()
    motivo_confianza: str | None = campo_motivo_confianza()

    @field_validator("respuesta_markdown")
    @classmethod
    def validate_markdown(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("La respuesta Markdown no puede estar vacía")
        return value

    @field_validator("beneficios")
    @classmethod
    def validate_benefits(cls, items: list[str]) -> list[str]:
        if any(not item.strip() or len(item) > 300 for item in items):
            raise ValueError("Cada beneficio debe tener entre 1 y 300 caracteres")
        return items

    @field_validator("limitaciones")
    @classmethod
    def validate_limitations(cls, items: list[str]) -> list[str]:
        if any(not item.strip() or len(item) > 300 for item in items):
            raise ValueError("Cada limitación debe tener entre 1 y 300 caracteres")
        return items

    @model_validator(mode="after")
    def validate_readiness(self) -> "AgentTurnResponse":
        has_open_questions = any(question.estado == QuestionState.PENDING for question in self.preguntas)
        expected = not (
            self.analisis.faltante
            or self.analisis.supuesta
            or self.analisis.ambigua
            or has_open_questions
            or self.fuera_de_alcance
        )
        if self.listo_para_redactor != expected:
            raise ValueError("listo_para_redactor no coincide con la compuerta conservadora")
        return self


class SendMessageRequest(ContractModel):
    request_id: UUID4
    message: str = Field(min_length=1, max_length=4000)

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El mensaje no puede estar vacío")
        return value


class CancelRequest(ContractModel):
    request_id: UUID4


class CreateConversationResponse(ContractModel):
    conversation_id: UUID4
    created_at: datetime
    expires_at: datetime
    message_limit: int = Field(ge=1)
    timeout_seconds: int = Field(ge=1)


class ResetResponse(CreateConversationResponse):
    replaced_conversation_id: UUID4 | None = None


class CancelResponse(ContractModel):
    canceled: bool
    turn_id: UUID4 | None = None
    reason: Literal["CANCELED", "NO_ACTIVE_TURN", "ALREADY_TERMINAL", "REQUEST_ID_MISMATCH"]


class ValidationIssue(ContractModel):
    field: str = Field(max_length=120)
    message: str = Field(max_length=300)


class ErrorDetail(ContractModel):
    code: ErrorCode
    message: str = Field(min_length=1, max_length=500)
    retryable: bool
    request_id: UUID4 | None = None
    retry_at: datetime | None = None
    field: str | None = Field(default=None, max_length=120)
    issues: list[ValidationIssue] | None = Field(default=None, max_length=20)


class ErrorResponse(ContractModel):
    error: ErrorDetail


class ModeloCheck(ContractModel):
    """Azure OpenAI: configuración del modelo (no se llama al modelo en cada consulta de salud)."""

    status: CheckStatus
    version: str | None = Field(default=None, max_length=40)
    agent: str | None = Field(default=None, max_length=80)
    configured_provider_id: str = Field(default="azure", max_length=80)
    configured_model_id: str | None = Field(default=None, max_length=160)
    selected_provider_id: str | None = Field(default=None, max_length=80)
    selected_model_id: str | None = Field(default=None, max_length=160)
    rejection_code: str | None = Field(default=None, max_length=80)
    rejection_reason: str | None = Field(default=None, max_length=500)


class McpCheck(ContractModel):
    status: CheckStatus
    tools: list[ToolName] = Field(max_length=5)

    @model_validator(mode="after")
    def validate_tool_set(self) -> "McpCheck":
        expected = {tool.value for tool in ToolName}
        actual = [tool.value for tool in self.tools]
        if len(actual) != len(set(actual)):
            raise ValueError("MCP no puede anunciar herramientas duplicadas")
        if self.status == CheckStatus.OK and set(actual) != expected:
            raise ValueError("MCP ok requiere exactamente las cuatro herramientas permitidas")
        return self


class ObservabilidadCheck(ContractModel):
    """Trazas en Application Insights: «disabled» sin APPLICATIONINSIGHTS_CONNECTION_STRING."""

    status: CheckStatus


class AlmacenamientoCheck(ContractModel):
    """Documentos de la HU: «disabled» si faltan las variables AZURE_STORAGE_*. No se consulta al proveedor:
    cada consulta de salud costaría una transacción."""

    status: CheckStatus


class HealthChecks(ContractModel):
    modelo: ModeloCheck
    mcp: McpCheck
    app_insights: ObservabilidadCheck = ObservabilidadCheck(status=CheckStatus.DISABLED)
    almacenamiento: AlmacenamientoCheck = AlmacenamientoCheck(status=CheckStatus.DISABLED)


class HealthResponse(ContractModel):
    status: HealthStatus
    checked_at: datetime
    backend_version: str = Field(max_length=40)
    timeout_seconds: int = Field(ge=1)
    message_limit: int = Field(ge=1)
    prompt_version: str | None = Field(default=None, max_length=40)
    prompt_hash: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    restart_required: bool
    checks: HealthChecks

    @model_validator(mode="after")
    def validate_ready_state(self) -> "HealthResponse":
        if self.status == HealthStatus.READY and (
            self.checks.modelo.status != CheckStatus.OK
            or self.checks.modelo.agent != "analista"
        ):
            raise ValueError("Health ready requiere el modelo configurado y el agente analista")
        if self.status == HealthStatus.READY and self.checks.mcp.status != CheckStatus.OK:
            raise ValueError("Health ready requiere MCP verificado")
        if self.status == HealthStatus.READY and self.checks.app_insights.status != CheckStatus.OK:
            raise ValueError("Health ready requiere Application Insights verificado")
        if self.status == HealthStatus.READY and self.restart_required:
            raise ValueError("Health ready no puede requerir reinicio")
        return self


class ContextPayload(ContractModel):
    current_state: dict[str, object]
    recent_turns: list[dict[str, str]] = Field(max_length=6)
    previous_summary: str = Field(default="", max_length=2000)
    current_message: str = Field(min_length=1, max_length=4000)
    tool_results: list[dict[str, object]] = Field(max_length=4)
    limitations: list[str] = Field(max_length=10)

    @model_validator(mode="after")
    def validate_total_context(self) -> "ContextPayload":
        if len(self.model_dump_json()) > 24_000:
            raise ValueError("El contexto total no puede exceder 24.000 caracteres")
        if not self.current_message.strip():
            raise ValueError("El mensaje actual no puede estar vacío")
        if any(not item.strip() or len(item) > 300 for item in self.limitations):
            raise ValueError("Cada limitación debe tener entre 1 y 300 caracteres")
        return self


class ConversationRecord(ContractModel):
    conversation_id: UUID4
    created_at: datetime
    last_activity_at: datetime
    expires_at: datetime
    generation: int = Field(ge=0)
    status: ConversationStatus
    active_turn_id: UUID4 | None = None
    context_turns: list["CompletedTurn"] = Field(default_factory=list)
    previous_summary: str = Field(default="", max_length=2000)
    analysis: Analysis | None = None
    questions: list[Question] = Field(default_factory=list, max_length=50)
    request_cache: dict[UUID, "TurnRecord"] = Field(default_factory=dict)
    last_sources: list[SourceConsultation] = Field(default_factory=list, max_length=4)
    prompt_version: str = Field(min_length=1, max_length=40)
    prompt_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    turns_count: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_conversation(self) -> "ConversationRecord":
        if self.expires_at < self.last_activity_at:
            raise ValueError("expires_at debe ser igual o posterior a last_activity_at")
        if self.status == ConversationStatus.PROCESSING and self.active_turn_id is None:
            raise ValueError("Una conversación procesando requiere un turno activo")
        return self


class TurnRecord(ContractModel):
    turn_id: UUID4
    request_id: UUID4
    conversation_id: UUID4
    message: str = Field(min_length=1, max_length=4000)
    message_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    status: TurnStatus
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    duration_ms: int | None = Field(default=None, ge=0)
    sesion_modelo_id: str | None = Field(default=None, repr=False)
    trace_id: str | None = Field(default=None, repr=False)
    tool_results: list[ToolExecution] = Field(default_factory=list, max_length=4)
    analysis: Analysis | None = None
    questions: list[Question] | None = None
    response: AgentTurnResponse | None = None
    error: ErrorDetail | None = None
    finish_reason: str | None = Field(default=None, max_length=80)
    model: str | None = Field(default=None, max_length=160)
    repair_attempts: int = Field(default=0, ge=0, le=1)
    cancel_requested_at: datetime | None = None
    invalidated_by_generation: int | None = Field(default=None, ge=0)

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El mensaje no puede estar vacío")
        return value


class CompletedTurn(ContractModel):
    turn_id: UUID4
    request_id: UUID4
    message: str = Field(min_length=1, max_length=4000)
    response: AgentTurnResponse
    completed_at: datetime


class EvaluationRecord(ContractModel):
    evaluation_id: str = Field(min_length=1, max_length=120)
    corpus_id: str = Field(min_length=1, max_length=120)
    sample_size: int = Field(ge=0)
    prompt_version: str = Field(min_length=1, max_length=40)
    prompt_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    commit: str = Field(min_length=1, max_length=80)
    metric: EvaluationMetric
    target: str = Field(min_length=1, max_length=120)
    value: float | None = None
    status: EvaluationStatus
    evidence: str = Field(min_length=1, max_length=500)
    measured_at: datetime | None = None
    notes: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def validate_measurement_state(self) -> "EvaluationRecord":
        if self.status == EvaluationStatus.NOT_MEASURED and (self.value is not None or self.measured_at is not None):
            raise ValueError("Una evaluación no medida no puede declarar valor ni fecha de medición")
        if self.status == EvaluationStatus.MEASURED and (self.value is None or self.measured_at is None):
            raise ValueError("Una evaluación medida requiere valor y fecha de medición")
        return self


ConversationRecord.model_rebuild()
