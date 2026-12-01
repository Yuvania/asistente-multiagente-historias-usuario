"""Translate private errors into the stable public REST envelope."""
from __future__ import annotations

import logging
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from agentes.analista.core.conversation_store import StoreError
from agentes.analista.core.models import ErrorCode, ErrorDetail, ErrorResponse, ValidationIssue
from agentes.equipo.analista.analista_service import OrchestrationError
from agentes.analista.memory.repositorio import RepositorioError
from agentes.documentos.documento_service import DocumentoError
from agentes.sistemas.sistema_service import SistemaError
from agentes.seguridad.repositorio_seguridad import SeguridadError

logger = logging.getLogger(__name__)


class WorkflowApiError(Exception):
    """A sanitized workflow API error using the Analyst error envelope."""

    def __init__(self, code: ErrorCode, message: str, *, status_code: int, retryable: bool = False,
                 retry_at: datetime | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message[:500]
        self.status_code = status_code
        self.retryable = retryable
        self.retry_at = retry_at  # cuándo vuelve la cuota del modelo, si el proveedor lo informó


def _status(code: ErrorCode) -> int:
    if code == ErrorCode.WORKFLOW_NOT_FOUND:
        return 404
    if code == ErrorCode.WORKFLOW_NOT_WAITING:
        return 409
    if code in {ErrorCode.WORKFLOW_TIMEOUT, ErrorCode.TURN_TIMEOUT}:
        return 504
    if code in {ErrorCode.DEPENDENCY_UNAVAILABLE, ErrorCode.MODEL_SERVICE_UNAVAILABLE, ErrorCode.MCP_UNAVAILABLE}:
        return 503
    if code == ErrorCode.INVALID_INPUT:
        return 400
    if code == ErrorCode.SESION_REQUERIDA:
        return 401
    if code == ErrorCode.PERMISO_DENEGADO:
        return 403
    if code in {ErrorCode.CONTRACT_INVALID, ErrorCode.CONTENIDO_BLOQUEADO}:
        return 422
    if code in {ErrorCode.CONVERSATION_NOT_FOUND, ErrorCode.REPOSITORY_NOT_FOUND}:
        return 404
    if code in {ErrorCode.TURN_IN_PROGRESS, ErrorCode.REQUEST_ID_CONFLICT, ErrorCode.TURN_CANCELLED, ErrorCode.TURN_INVALIDATED}:
        return 409
    if code == ErrorCode.AGENT_OUTPUT_INVALID:
        return 502
    if code == ErrorCode.TURN_TIMEOUT:
        return 504
    if code == ErrorCode.PRESUPUESTO_AGOTADO:
        return 429
    if code in {ErrorCode.HU_FIRMADA, ErrorCode.DOCUMENTO_DUPLICADO}:
        return 409
    if code == ErrorCode.DOCUMENTO_INVALIDO:
        return 400
    if code == ErrorCode.DOCUMENTO_DEMASIADO_GRANDE:
        return 413
    if code == ErrorCode.DOCUMENTO_NO_ENCONTRADO:
        return 404
    if code in {ErrorCode.ALMACENAMIENTO_NO_CONFIGURADO, ErrorCode.ALMACENAMIENTO_NO_DISPONIBLE}:
        return 503
    if code in {ErrorCode.MODEL_RATE_LIMITED, ErrorCode.MODEL_UNAVAILABLE}:
        return 503
    if code in {
        ErrorCode.MODEL_SERVICE_UNAVAILABLE, ErrorCode.MODEL_AUTH_FAILED,
        ErrorCode.MCP_UNAVAILABLE, ErrorCode.PROMPT_INVALID,
        ErrorCode.PROMPT_RESTART_REQUIRED, ErrorCode.CAPACITY_EXCEEDED,
    }:
        return 503
    if code == ErrorCode.INVALID_REQUEST or code in {ErrorCode.MESSAGE_EMPTY, ErrorCode.MESSAGE_TOO_LONG}:
        return 422
    return 500


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(WorkflowApiError)
    async def workflow_api_error(_: Request, exc: WorkflowApiError) -> JSONResponse:
        detail = ErrorDetail(code=exc.code, message=exc.message, retryable=exc.retryable, retry_at=exc.retry_at)
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(error=detail).model_dump(mode="json"),
        )

    @app.exception_handler(StoreError)
    async def store_error(_: Request, exc: StoreError) -> JSONResponse:
        detail = ErrorDetail(code=exc.code, message=exc.message, retryable=exc.retryable)
        return JSONResponse(status_code=_status(exc.code), content=ErrorResponse(error=detail).model_dump(mode="json"))

    @app.exception_handler(RepositorioError)
    async def repositorio_error(_: Request, exc: RepositorioError) -> JSONResponse:
        code = ErrorCode.REPOSITORY_NOT_FOUND if exc.not_found else ErrorCode.INVALID_REQUEST
        detail = ErrorDetail(code=code, message=exc.message[:500], retryable=False)
        return JSONResponse(status_code=_status(code), content=ErrorResponse(error=detail).model_dump(mode="json"))

    @app.exception_handler(DocumentoError)
    async def documento_error(_: Request, exc: DocumentoError) -> JSONResponse:
        code = ErrorCode(exc.codigo)
        detail = ErrorDetail(code=code, message=exc.mensaje[:500],
                             retryable=code == ErrorCode.ALMACENAMIENTO_NO_DISPONIBLE)
        return JSONResponse(status_code=_status(code), content=ErrorResponse(error=detail).model_dump(mode="json"))

    @app.exception_handler(SistemaError)
    async def sistema_error(_: Request, exc: SistemaError) -> JSONResponse:
        code = ErrorCode.REPOSITORY_NOT_FOUND if exc.no_encontrado else ErrorCode.INVALID_INPUT
        detail = ErrorDetail(code=code, message=exc.mensaje[:500], retryable=False)
        return JSONResponse(status_code=_status(code), content=ErrorResponse(error=detail).model_dump(mode="json"))

    @app.exception_handler(SeguridadError)
    async def seguridad_error(_: Request, exc: SeguridadError) -> JSONResponse:
        code = ErrorCode.REPOSITORY_NOT_FOUND if exc.no_encontrado else ErrorCode.INVALID_INPUT
        detail = ErrorDetail(code=code, message=exc.mensaje[:500], retryable=False)
        return JSONResponse(status_code=_status(code), content=ErrorResponse(error=detail).model_dump(mode="json"))

    @app.exception_handler(OrchestrationError)
    async def orchestration_error(_: Request, exc: OrchestrationError) -> JSONResponse:
        # Deja la causa en los logs del hosting: el código HTTP solo no dice qué falló.
        logger.warning(
            "turno_fallido",
            extra={"event": "turno_fallido", "error_code": exc.code.value, "status": _status(exc.code)},
        )
        detail = ErrorDetail(
            code=exc.code, message=str(exc), retryable=exc.retryable, retry_at=exc.retry_at,
        )
        return JSONResponse(status_code=_status(exc.code), content=ErrorResponse(error=detail).model_dump(mode="json"))

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        issues = [
            ValidationIssue(field=".".join(str(part) for part in item.get("loc", ()) if part != "body")[:120],
                            message=str(item.get("msg", "Valor inválido"))[:300])
            for item in exc.errors()[:20]
        ]
        detail = ErrorDetail(
            code=ErrorCode.INVALID_REQUEST,
            message="La solicitud no cumple el contrato.",
            retryable=False,
            issues=issues,
        )
        return JSONResponse(status_code=422, content=ErrorResponse(error=detail).model_dump(mode="json"))
