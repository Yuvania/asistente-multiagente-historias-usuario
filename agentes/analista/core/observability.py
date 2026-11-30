"""Trazas de los turnos, sin contenido y sin bloquear nunca al agente: Langfuse y/o Azure Application Insights."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from time import monotonic
from typing import Any

from langfuse import Langfuse, propagate_attributes
from langfuse.types import MaskOtelSpansParams, MaskOtelSpansResult, OtelSpanPatch

from agentes.analista.core.app_insights_service import ROL_NUBE, AppInsightsService, id_operacion, nuevo_id
from agentes.analista.core.opencode_client import OpenCodeSettings
from agentes.metricas.registro_consumo import contexto_actual


logger = logging.getLogger(__name__)
_SENSITIVE_ATTRIBUTE_PARTS = (
    "gen_ai.prompt", "gen_ai.completion", "gen_ai.input", "gen_ai.output",
    "langfuse.observation.input", "langfuse.observation.output",
    "langfuse.trace.input", "langfuse.trace.output", "authorization",
)


def mask_otel_spans(*, params: MaskOtelSpansParams) -> MaskOtelSpansResult:
    """Mask content attributes while retaining operational metadata."""
    patches: dict[Any, OtelSpanPatch] = {}
    for identifier, span in params.spans.items():
        updates = {
            key: "[REDACTED]"
            for key in span.attributes
            if any(part in key.lower() for part in _SENSITIVE_ATTRIBUTE_PARTS)
        }
        if updates:
            patches[identifier] = OtelSpanPatch(set_attributes=updates)
    return MaskOtelSpansResult(span_patches=patches)


class _InsightsSpan:
    """Lo necesario para enviar una pieza a Application Insights al terminar (sin contenido)."""

    def __init__(self, servicio: AppInsightsService, *, tipo: str, nombre: str, operacion: str, padre: str | None,
                 sesion: str | None, nombre_operacion: str | None, metadata: Mapping[str, Any] | None = None,
                 kind: str = "span") -> None:
        self.servicio = servicio
        self.tipo = tipo
        self.nombre = nombre
        self.identificador = nuevo_id()
        self.operacion = operacion
        self.padre = padre
        self.sesion = sesion
        self.nombre_operacion = nombre_operacion
        self.metadata = dict(metadata or {})
        self.kind = kind
        self.inicio = datetime.now(UTC)

    def hijo(self, *, kind: str, name: str, metadata: Mapping[str, Any] | None) -> "_InsightsSpan":
        return _InsightsSpan(self.servicio, tipo="dependency", nombre=name, operacion=self.operacion,
                             padre=self.identificador, sesion=self.sesion, nombre_operacion=self.nombre_operacion,
                             metadata=metadata, kind=kind)

    def enviar(self, metadata: Mapping[str, Any]) -> None:
        duracion = int(metadata.get("duration_ms", 0) or 0)
        error_code = metadata.get("error_code")
        propiedad = {**self.metadata, **metadata}
        codigo = str(error_code or metadata.get("status") or "ok")
        if self.tipo == "request":
            self.servicio.solicitud(identificador=self.identificador, nombre=self.nombre, inicio=self.inicio,
                                    duracion_ms=duracion, exito=not error_code, codigo=codigo, operacion=self.operacion,
                                    padre=self.padre, sesion=self.sesion, propiedad=propiedad,
                                    nombre_operacion=self.nombre_operacion)
        else:
            self.servicio.dependencia(identificador=self.identificador, nombre=self.nombre, tipo=f"agente.{self.kind}",
                                      destino=ROL_NUBE, inicio=self.inicio, duracion_ms=duracion, exito=not error_code,
                                      codigo=codigo, operacion=self.operacion, padre=self.padre, sesion=self.sesion,
                                      propiedad=propiedad, nombre_operacion=self.nombre_operacion)


class _Operation:
    def __init__(self, span: Any = None, on_export_failure: Any = None, insights: _InsightsSpan | None = None) -> None:
        self.span = span
        self.on_export_failure = on_export_failure
        self.insights = insights
        self.started = monotonic()

    def finish(self, *, status: str, error_code: str | None = None, metadata: Mapping[str, Any] | None = None) -> None:
        if self.span is None and self.insights is None:
            return
        safe_metadata = {"status": status, "duration_ms": max(0, int((monotonic() - self.started) * 1000))}
        if error_code:
            safe_metadata["error_code"] = error_code
        if metadata:
            safe_metadata.update({key: value for key, value in metadata.items() if value is not None})
        if self.insights is not None:
            try:
                self.insights.enviar(safe_metadata)
            except Exception:
                logger.warning("app_insights_operacion_fallida", extra={"event": "app_insights_operacion_fallida",
                                                                       "error_code": "APP_INSIGHTS_EXPORT_FAILED"})
            self.insights = None
        if self.span is None:
            return
        try:
            self.span.update(metadata=safe_metadata, level="ERROR" if error_code else "DEFAULT")
            self.span.end()
        except Exception:
            if self.on_export_failure:
                self.on_export_failure()
            logger.warning("langfuse_span_failed", extra={"event": "langfuse_span_failed", "error_code": "LANGFUSE_EXPORT_FAILED"})
            self.span = None


class TurnTrace(_Operation):
    def operation(self, *, kind: str, name: str, metadata: Mapping[str, Any] | None = None) -> _Operation:
        insights = self.insights.hijo(kind=kind, name=name, metadata=metadata) if self.insights is not None else None
        if self.span is None:
            return _Operation(insights=insights)
        try:
            span = self.span.start_observation(as_type=kind, name=name, metadata=dict(metadata or {}))
            return _Operation(span, self.on_export_failure, insights)
        except Exception:
            if self.on_export_failure:
                self.on_export_failure()
            logger.warning("langfuse_child_span_failed", extra={"event": "langfuse_child_span_failed", "error_code": "LANGFUSE_EXPORT_FAILED"})
            return _Operation(insights=insights)


class Observability:
    """Trazas en Langfuse y/o Application Insights, solo si están configurados; un fallo nunca bloquea al agente."""

    insights: AppInsightsService | None = None

    def __init__(self, client: Langfuse | None = None, insights: AppInsightsService | None = None) -> None:
        self.client = client
        self.insights = insights
        self.export_failed = False

    @property
    def enabled(self) -> bool:
        return self.client is not None or self.insights is not None

    @property
    def langfuse_status(self) -> str:
        if self.client is None:
            return "degraded" if self.export_failed else "disabled"
        return "degraded" if self.export_failed else "ok"

    @property
    def app_insights_status(self) -> str:
        return self.insights.health_status if self.insights is not None else "disabled"

    @property
    def health_status(self) -> str:
        """«ok» si al menos un destino está configurado y ninguno falla; «disabled» si no hay ninguno."""
        lista_estado = [estado for estado in (self.langfuse_status, self.app_insights_status) if estado != "disabled"]
        if not lista_estado:
            return "disabled"
        return "degraded" if "degraded" in lista_estado else "ok"

    def _mark_export_failed(self) -> None:
        self.export_failed = True

    @classmethod
    def from_settings(cls, settings: OpenCodeSettings) -> "Observability":
        insights = AppInsightsService.desde_entorno()
        public_key = settings.langfuse_public_key.get_secret_value()
        secret_key = settings.langfuse_secret_key.get_secret_value()
        if not public_key or not secret_key:
            return cls(insights=insights)
        try:
            client = Langfuse(
                public_key=public_key,
                secret_key=secret_key,
                base_url=settings.langfuse_base_url,
                mask_otel_spans=mask_otel_spans,
            )
            return cls(client, insights)
        except Exception:
            logger.warning("langfuse_init_failed", extra={"event": "langfuse_init_failed", "error_code": "LANGFUSE_DISABLED"})
            instance = cls(insights=insights)
            instance.export_failed = True
            return instance

    def _insights_turno(self, *, conversation_id: Any, request_id: Any, turn_id: Any) -> _InsightsSpan | None:
        if self.insights is None:
            return None
        contexto = contexto_actual()
        semilla = contexto.workflow_id or f"{conversation_id}:{request_id}:{turn_id}"
        return _InsightsSpan(
            self.insights, tipo="request", nombre="analyst-turn", operacion=id_operacion(semilla), padre=None,
            sesion=(contexto.historia_id or contexto.workflow_id or None),
            nombre_operacion=f"historia-{contexto.modo}" if contexto.workflow_id else "analyst-turn",
            metadata={"conversation_id": str(conversation_id), "request_id": str(request_id), "turn_id": str(turn_id),
                      "workflow_id": contexto.workflow_id, "historia_id": contexto.historia_id, "modo": contexto.modo},
        )

    def start_turn(self, *, conversation_id: Any, request_id: Any, turn_id: Any) -> TurnTrace:
        insights = self._insights_turno(conversation_id=conversation_id, request_id=request_id, turn_id=turn_id)
        if self.client is None:
            return TurnTrace(insights=insights)
        try:
            # Dentro de un flujo, el turno va a la misma traza y sesión que el consumo de la historia
            # (ver MetricasService._enviar_a_langfuse): en Langfuse › Sessions se ve la historia completa.
            contexto = contexto_actual()
            contexto_traza = (
                {"trace_id": self.client.create_trace_id(seed=contexto.workflow_id)} if contexto.workflow_id else None
            )
            with propagate_attributes(
                session_id=(contexto.historia_id or contexto.workflow_id or None),
                trace_name=f"historia-{contexto.modo}" if contexto.workflow_id else "analyst-turn",
                tags=[contexto.modo] if contexto.workflow_id else None,
            ):
                span = self.client.start_observation(
                    trace_context=contexto_traza,
                    as_type="chain",
                    name="analyst-turn",
                    metadata={
                        "conversation_id": str(conversation_id),
                        "request_id": str(request_id),
                        "turn_id": str(turn_id),
                    },
                )
            return TurnTrace(span, self._mark_export_failed, insights)
        except Exception:
            self._mark_export_failed()
            logger.warning("langfuse_turn_span_failed", extra={"event": "langfuse_turn_span_failed", "error_code": "LANGFUSE_EXPORT_FAILED"})
            return TurnTrace(insights=insights)

    async def shutdown(self, timeout_seconds: float = 2.0) -> None:
        if self.insights is not None:
            try:
                await asyncio.wait_for(asyncio.to_thread(self.insights.cerrar), timeout=timeout_seconds)
            except Exception:
                logger.warning("app_insights_cierre_fallido", extra={"event": "app_insights_cierre_fallido",
                                                                     "error_code": "APP_INSIGHTS_EXPORT_FAILED"})
        if self.client is None:
            return

        def flush_and_shutdown() -> None:
            self.client.flush()
            self.client.shutdown()

        try:
            await asyncio.wait_for(asyncio.to_thread(flush_and_shutdown), timeout=timeout_seconds)
        except Exception:
            self._mark_export_failed()
            logger.warning("langfuse_shutdown_failed", extra={"event": "langfuse_shutdown_failed", "error_code": "LANGFUSE_EXPORT_FAILED"})
