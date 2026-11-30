"""Telemetría en Azure Application Insights por su API de ingesta (REST con httpx, sin SDK adicional).

Se activa con la variable estándar ``APPLICATIONINSIGHTS_CONNECTION_STRING`` (la «cadena de conexión» del recurso).
Igual que con Langfuse, solo viajan metadatos: identificadores, agente, etapa, estado, códigos de error, duración,
tokens y costo; nunca el texto de la HU, de las preguntas ni de las respuestas del modelo.

Correlación (Application Insights › Búsqueda de transacciones / Mapa de aplicación):
- ``operation_Id``: el mismo para todo un flujo (se deriva del id del flujo), como una traza de Langfuse.
- ``session_Id``: la HU (o el flujo), como una sesión de Langfuse.
- Turno de un agente → *request*; plan, herramienta MCP o llamada al modelo → *dependency* hija del turno.

El envío es en segundo plano y por lotes: un fallo de Application Insights nunca detiene a los agentes.
"""
from __future__ import annotations

import hashlib
import logging
import os
import queue
import threading
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import httpx

logger = logging.getLogger(__name__)

ROL_NUBE = "historias-de-usuario"
TAMANO_LOTE = 50
INTERVALO_SEGUNDOS = 5.0
LIMITE_COLA = 2000
_VALOR_PERMITIDO = (str, int, float, bool)


def leer_cadena_conexion(cadena: str) -> tuple[str, str] | None:
    """(clave de instrumentación, endpoint de ingesta) o None si la cadena no sirve."""
    parte = {}
    for segmento in cadena.split(";"):
        if "=" in segmento:
            clave, valor = segmento.split("=", 1)
            parte[clave.strip().casefold()] = valor.strip()
    clave_instrumentacion = parte.get("instrumentationkey", "")
    endpoint = parte.get("ingestionendpoint", "https://dc.services.visualstudio.com").rstrip("/")
    try:
        uuid.UUID(clave_instrumentacion)
    except ValueError:
        return None
    if not endpoint.startswith("https://"):
        return None
    return clave_instrumentacion, endpoint


def id_operacion(semilla: str) -> str:
    """Id de operación W3C (32 hex) estable para un flujo: todas sus piezas quedan en la misma transacción."""
    return hashlib.md5(semilla.encode("utf-8"), usedforsecurity=False).hexdigest()


def nuevo_id() -> str:
    return uuid.uuid4().hex[:16]


def duracion_texto(milisegundo: int) -> str:
    segundo_total, ms = divmod(max(0, int(milisegundo)), 1000)
    minuto_total, segundo = divmod(segundo_total, 60)
    hora_total, minuto = divmod(minuto_total, 60)
    dia, hora = divmod(hora_total, 24)
    return f"{dia}.{hora:02d}:{minuto:02d}:{segundo:02d}.{ms:03d}0000"


def _propiedad_segura(metadata: Mapping[str, Any] | None) -> dict[str, str]:
    return {str(clave): str(valor)[:256] for clave, valor in (metadata or {}).items()
            if valor is not None and isinstance(valor, _VALOR_PERMITIDO)}


class AppInsightsService:
    """Cola en memoria y un hilo que envía lotes a la API de ingesta de Application Insights."""

    def __init__(self, clave_instrumentacion: str, endpoint: str, *, transporte: httpx.BaseTransport | None = None,
                 iniciar_hilo: bool = True) -> None:
        self.clave_instrumentacion = clave_instrumentacion
        self.endpoint = endpoint
        self.fallido = False
        self._cola: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=LIMITE_COLA)
        self._cliente = httpx.Client(timeout=httpx.Timeout(10.0, connect=5.0), transport=transporte)
        self._detener = threading.Event()
        self._hilo: threading.Thread | None = None
        if iniciar_hilo:
            self._hilo = threading.Thread(target=self._trabajar, name="app-insights", daemon=True)
            self._hilo.start()

    @classmethod
    def desde_entorno(cls) -> "AppInsightsService | None":
        cadena = (os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING") or "").strip()
        if not cadena:
            return None
        valor = leer_cadena_conexion(cadena)
        if valor is None:
            logger.warning("app_insights_cadena_invalida", extra={"event": "app_insights_cadena_invalida",
                                                                  "error_code": "APP_INSIGHTS_CONFIGURACION_INVALIDA"})
            return None
        return cls(*valor)

    @property
    def health_status(self) -> str:
        return "degraded" if self.fallido else "ok"

    # --- Elementos de telemetría ----------------------------------------------------------------------
    def _sobre(self, tipo: str, base: dict[str, Any], *, inicio: datetime, operacion: str, padre: str | None,
               sesion: str | None, nombre_operacion: str | None) -> dict[str, Any]:
        etiqueta = {"ai.cloud.role": ROL_NUBE, "ai.operation.id": operacion}
        if padre:
            etiqueta["ai.operation.parentId"] = padre
        if sesion:
            etiqueta["ai.session.id"] = sesion
        if nombre_operacion:
            etiqueta["ai.operation.name"] = nombre_operacion
        return {
            "name": f"Microsoft.ApplicationInsights.{tipo}",
            "time": inicio.astimezone(UTC).isoformat(),
            "iKey": self.clave_instrumentacion,
            "tags": etiqueta,
            "data": {"baseType": f"{tipo}Data", "baseData": {"ver": 2, **base}},
        }

    def solicitud(self, *, identificador: str, nombre: str, inicio: datetime, duracion_ms: int, exito: bool,
                  codigo: str, operacion: str, padre: str | None = None, sesion: str | None = None,
                  propiedad: Mapping[str, Any] | None = None, nombre_operacion: str | None = None) -> None:
        """Un turno de agente (o una etapa del flujo)."""
        self._encolar(self._sobre("Request", {
            "id": identificador, "name": nombre, "duration": duracion_texto(duracion_ms), "success": exito,
            "responseCode": codigo, "properties": _propiedad_segura(propiedad),
        }, inicio=inicio, operacion=operacion, padre=padre, sesion=sesion, nombre_operacion=nombre_operacion or nombre))

    def dependencia(self, *, identificador: str, nombre: str, tipo: str, destino: str, inicio: datetime,
                    duracion_ms: int, exito: bool, codigo: str, operacion: str, padre: str | None = None,
                    sesion: str | None = None, propiedad: Mapping[str, Any] | None = None,
                    medida: Mapping[str, float] | None = None, nombre_operacion: str | None = None) -> None:
        """Una llamada al modelo, a una herramienta MCP o un paso interno."""
        base: dict[str, Any] = {
            "id": identificador, "name": nombre, "type": tipo, "target": destino, "duration": duracion_texto(duracion_ms),
            "success": exito, "resultCode": codigo, "properties": _propiedad_segura(propiedad),
        }
        if medida:
            base["measurements"] = {str(clave): float(valor) for clave, valor in medida.items() if valor is not None}
        self._encolar(self._sobre("RemoteDependency", base, inicio=inicio, operacion=operacion, padre=padre,
                                  sesion=sesion, nombre_operacion=nombre_operacion))

    # --- Envío ---------------------------------------------------------------------------------------
    def _encolar(self, sobre: dict[str, Any]) -> None:
        try:
            self._cola.put_nowait(sobre)
        except queue.Full:
            self.fallido = True
            logger.warning("app_insights_cola_llena", extra={"event": "app_insights_cola_llena",
                                                             "error_code": "APP_INSIGHTS_COLA_LLENA"})

    def enviar_pendiente(self) -> int:
        """Envía lo que haya en la cola, en lotes. Devuelve cuántos elementos aceptó Application Insights."""
        aceptado = 0
        while True:
            lote: list[dict[str, Any]] = []
            while len(lote) < TAMANO_LOTE:
                try:
                    lote.append(self._cola.get_nowait())
                except queue.Empty:
                    break
            if not lote:
                return aceptado
            try:
                respuesta = self._cliente.post(f"{self.endpoint}/v2/track", json=lote)
            except httpx.HTTPError as exc:
                self.fallido = True
                logger.warning("app_insights_envio_fallido", extra={"event": "app_insights_envio_fallido",
                                                                    "error_code": f"APP_INSIGHTS_{type(exc).__name__.upper()}"})
                return aceptado
            if respuesta.status_code in (200, 206):
                self.fallido = False
                try:
                    aceptado += int(respuesta.json().get("itemsAccepted", len(lote)))
                except ValueError:
                    aceptado += len(lote)
            else:
                self.fallido = True
                logger.warning("app_insights_envio_fallido", extra={"event": "app_insights_envio_fallido",
                                                                    "error_code": f"APP_INSIGHTS_HTTP_{respuesta.status_code}"})
                return aceptado

    def _trabajar(self) -> None:
        while not self._detener.wait(INTERVALO_SEGUNDOS):
            self.enviar_pendiente()

    def cerrar(self) -> None:
        self._detener.set()
        self.enviar_pendiente()
        self._cliente.close()
