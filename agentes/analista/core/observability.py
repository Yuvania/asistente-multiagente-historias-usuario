"""Trazas de los turnos en Azure Application Insights, sin contenido y sin bloquear nunca al agente."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from time import monotonic
from typing import Any

from agentes.analista.core.app_insights_service import ROL_NUBE, AppInsightsService, id_operacion, nuevo_id
from agentes.metricas.registro_consumo import contexto_actual


logger = logging.getLogger(__name__)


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
    def __init__(self, insights: _InsightsSpan | None = None) -> None:
        self.insights = insights
        self.started = monotonic()

    def finish(self, *, status: str, error_code: str | None = None, metadata: Mapping[str, Any] | None = None) -> None:
        if self.insights is None:
            return
        safe_metadata = {"status": status, "duration_ms": max(0, int((monotonic() - self.started) * 1000))}
        if error_code:
            safe_metadata["error_code"] = error_code
        if metadata:
            safe_metadata.update({key: value for key, value in metadata.items() if value is not None})
        try:
            self.insights.enviar(safe_metadata)
        except Exception:
            logger.warning("app_insights_operacion_fallida", extra={"event": "app_insights_operacion_fallida",
                                                                   "error_code": "APP_INSIGHTS_EXPORT_FAILED"})
        self.insights = None


class TurnTrace(_Operation):
    def operation(self, *, kind: str, name: str, metadata: Mapping[str, Any] | None = None) -> _Operation:
        insights = self.insights.hijo(kind=kind, name=name, metadata=metadata) if self.insights is not None else None
        return _Operation(insights)


class Observability:
    """Trazas en Application Insights, solo si está configurado; un fallo nunca bloquea al agente."""

    insights: AppInsightsService | None = None

    def __init__(self, insights: AppInsightsService | None = None) -> None:
        self.insights = insights

    @property
    def enabled(self) -> bool:
        return self.insights is not None

    @property
    def health_status(self) -> str:
        """«ok» si está configurado y envía; «degraded» si falla el envío; «disabled» si no está configurado."""
        return self.insights.health_status if self.insights is not None else "disabled"

    @classmethod
    def from_environment(cls) -> "Observability":
        return cls(AppInsightsService.desde_entorno())

    def start_turn(self, *, conversation_id: Any, request_id: Any, turn_id: Any) -> TurnTrace:
        if self.insights is None:
            return TurnTrace()
        contexto = contexto_actual()
        # Dentro de un flujo, todos los turnos de la historia comparten operación: en Application Insights se ve
        # la historia completa (Transaction search › operation_Id).
        semilla = contexto.workflow_id or f"{conversation_id}:{request_id}:{turn_id}"
        return TurnTrace(_InsightsSpan(
            self.insights, tipo="request", nombre="analyst-turn", operacion=id_operacion(semilla), padre=None,
            sesion=(contexto.historia_id or contexto.workflow_id or None),
            nombre_operacion=f"historia-{contexto.modo}" if contexto.workflow_id else "analyst-turn",
            metadata={"conversation_id": str(conversation_id), "request_id": str(request_id), "turn_id": str(turn_id),
                      "workflow_id": contexto.workflow_id, "historia_id": contexto.historia_id, "modo": contexto.modo},
        ))

    async def shutdown(self, timeout_seconds: float = 2.0) -> None:
        if self.insights is None:
            return
        try:
            await asyncio.wait_for(asyncio.to_thread(self.insights.cerrar), timeout=timeout_seconds)
        except Exception:
            logger.warning("app_insights_cierre_fallido", extra={"event": "app_insights_cierre_fallido",
                                                                 "error_code": "APP_INSIGHTS_EXPORT_FAILED"})
