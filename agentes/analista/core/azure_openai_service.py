"""Cliente directo a Azure OpenAI para los agentes, sin OpenCode en medio.

Tiene la misma forma que ``OpenCodeClient`` (crear sesión, enviar el mensaje, esperar la respuesta, cancelar y elegir
el modelo principal o liviano), así que los agentes, el ciclo Percibir → Pensar → Actuar, el MCP, el RAG, los topes de
gasto, las métricas y las trazas no cambian. Se elige con ``MOTOR_MODELO=azure`` (ver ``motor_modelo.py``).

- **Modelos:** ``AZURE_OPENAI_MODELO`` (principal) y ``AZURE_OPENAI_MODELO_LIVIANO`` (model router; vacío = el
  principal). Son nombres de *despliegues* del recurso de Azure OpenAI.
- **Endpoint:** ``AZURE_OPENAI_ENDPOINT`` (el mismo de los embeddings). Se usa la API v1 de Azure OpenAI
  (``/openai/v1/chat/completions``), que no necesita versión de API.
- **Autenticación** (``AZURE_OPENAI_AUTENTICACION``):
  - ``clave`` (por defecto): ``AZURE_OPENAI_API_KEY``.
  - ``entra``: sin clave de API; la aplicación registrada en Entra ID (``ENTRA_TENANT_ID``, ``ENTRA_CLIENT_ID``,
    ``ENTRA_CLIENT_SECRET``) pide un token. Requiere el rol «Cognitive Services OpenAI User» sobre el recurso.
  - ``identidad``: *managed identity* de Azure (cuando la app corre en Azure); ``AZURE_CLIENT_ID`` elige una
    identidad asignada por el usuario.
- **Sesión:** la conversación de un turno se guarda en memoria (mensaje de sistema = prompt del agente) y se descarta
  al terminar. Ningún contenido se registra: solo tokens, costo, duración y códigos de error.
- **Sin herramientas:** el modelo no recibe herramientas; el MCP lo ejecuta el backend (igual que con OpenCode).
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
import uuid
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

import httpx

from agentes.analista.core.agent_registry import AgentId, get_agent_spec
from agentes.analista.core.opencode_client import NIVEL_LIVIANO, OpenCodeClientError, OpenCodeSettings
from agentes.analista.core.prompt_loader import PromptSnapshot, load_prompt
from agentes.metricas.registro_consumo import (
    PresupuestoAgotadoError,
    precio_configurado,
    registrar_uso,
    uso_desde_mensaje,
    verificar_presupuesto,
)

logger = logging.getLogger(__name__)

PROVEEDOR = "azure"
AMBITO_TOKEN = "https://cognitiveservices.azure.com/.default"
MAXIMO_TOKEN_SALIDA = 16_000
_MARGEN_TOKEN_SEGUNDO = 120


@dataclass(frozen=True)
class ConfiguracionAzureOpenAI:
    endpoint: str = ""
    modelo: str = ""
    modelo_liviano: str = ""
    autenticacion: str = "clave"
    clave: str | None = field(default=None, repr=False)

    @classmethod
    def desde_entorno(cls) -> "ConfiguracionAzureOpenAI":
        return cls(
            endpoint=(os.environ.get("AZURE_OPENAI_ENDPOINT") or "").strip().rstrip("/"),
            modelo=(os.environ.get("AZURE_OPENAI_MODELO") or "").strip(),
            modelo_liviano=(os.environ.get("AZURE_OPENAI_MODELO_LIVIANO") or "").strip(),
            autenticacion=(os.environ.get("AZURE_OPENAI_AUTENTICACION") or "clave").strip().casefold() or "clave",
            clave=(os.environ.get("AZURE_OPENAI_API_KEY") or "").strip() or None,
        )

    def validar(self) -> None:
        if not self.endpoint.startswith("https://") or not urlsplit(self.endpoint).hostname:
            raise OpenCodeClientError("OPENCODE_AUTH_FAILED", "Falta configurar AZURE_OPENAI_ENDPOINT (https).")
        if not self.modelo:
            raise OpenCodeClientError("MODEL_UNAVAILABLE", "Falta configurar AZURE_OPENAI_MODELO (nombre del despliegue).")
        if self.autenticacion not in {"clave", "entra", "identidad"}:
            raise OpenCodeClientError("OPENCODE_AUTH_FAILED", "AZURE_OPENAI_AUTENTICACION debe ser clave, entra o identidad.")
        if self.autenticacion == "clave" and not self.clave:
            raise OpenCodeClientError("OPENCODE_AUTH_FAILED", "Falta configurar AZURE_OPENAI_API_KEY.")


class _TokenEntra:
    """Token de Entra ID para Azure OpenAI (aplicación registrada o managed identity), con caché de MSAL."""

    _cache: dict[str, tuple[str, float]] = {}

    def __init__(self, modo: str) -> None:
        self.modo = modo

    def _pedir(self) -> tuple[str, float]:
        import msal

        if self.modo == "identidad":
            client_id = (os.environ.get("AZURE_CLIENT_ID") or "").strip()
            identidad = (msal.UserAssignedManagedIdentity(client_id=client_id) if client_id
                         else msal.SystemAssignedManagedIdentity())
            import requests

            aplicacion = msal.ManagedIdentityClient(identidad, http_client=requests.Session())
            resultado = aplicacion.acquire_token_for_client(resource="https://cognitiveservices.azure.com")
        else:
            tenant = (os.environ.get("ENTRA_TENANT_ID") or "").strip()
            client_id = (os.environ.get("ENTRA_CLIENT_ID") or "").strip()
            secreto = (os.environ.get("ENTRA_CLIENT_SECRET") or "").strip()
            if not (tenant and client_id and secreto):
                raise OpenCodeClientError("OPENCODE_AUTH_FAILED", "Faltan ENTRA_TENANT_ID, ENTRA_CLIENT_ID o ENTRA_CLIENT_SECRET.")
            aplicacion = msal.ConfidentialClientApplication(
                client_id, authority=f"https://login.microsoftonline.com/{tenant}", client_credential=secreto)
            resultado = aplicacion.acquire_token_for_client(scopes=[AMBITO_TOKEN])
        token = resultado.get("access_token") if isinstance(resultado, Mapping) else None
        if not token:
            codigo = str(resultado.get("error", "desconocido"))[:40] if isinstance(resultado, Mapping) else "desconocido"
            logger.warning("azure_openai_token_fallido", extra={"event": "azure_openai_token_fallido", "error_code": codigo})
            raise OpenCodeClientError("OPENCODE_AUTH_FAILED", "Entra ID no entregó un token para Azure OpenAI.")
        vence = time.time() + float(resultado.get("expires_in", 3600) or 3600)
        return token, vence

    async def obtener(self) -> str:
        guardado = self._cache.get(self.modo)
        if guardado and guardado[1] - _MARGEN_TOKEN_SEGUNDO > time.time():
            return guardado[0]
        token, vence = await asyncio.to_thread(self._pedir)
        self._cache[self.modo] = (token, vence)
        return token


def _retry_at(respuesta: httpx.Response) -> datetime | None:
    for nombre, divisor in (("retry-after-ms", 1000.0), ("retry-after", 1.0)):
        valor = respuesta.headers.get(nombre)
        if valor:
            try:
                return datetime.now(UTC) + timedelta(seconds=float(valor) / divisor)
            except ValueError:
                logger.info("azure_openai_retry_after_invalido", extra={"event": "azure_openai_retry_after_invalido"})
    return None


def _es_filtro_contenido(respuesta: httpx.Response) -> bool:
    try:
        error = respuesta.json().get("error", {})
    except ValueError:
        return False
    return isinstance(error, Mapping) and "content_filter" in str(error.get("code", "")).lower()


class AzureOpenAIService:
    """Misma interfaz que ``OpenCodeClient``; habla directo con Azure OpenAI."""

    motor = PROVEEDOR

    def __init__(
        self,
        settings: OpenCodeSettings | None = None,
        *,
        client: httpx.AsyncClient | None = None,
        prompt: PromptSnapshot | None = None,
        agent_id: AgentId | str = AgentId.ANALYST,
        configuracion: ConfiguracionAzureOpenAI | None = None,
    ) -> None:
        self.settings = settings or OpenCodeSettings.from_environment()
        self.configuracion = configuracion or ConfiguracionAzureOpenAI.desde_entorno()
        self.configuracion.validar()
        try:
            self.agent_spec = get_agent_spec(agent_id)
        except ValueError as exc:
            raise OpenCodeClientError("OPENCODE_INCOMPATIBLE", "El agente solicitado no está configurado.") from exc
        self.agent_id = self.agent_spec.agent_id.value
        self.prompt = prompt or load_prompt(self.agent_spec.prompt_path)
        self._client = client
        self._owns_client = client is None
        self._deadline: float | None = None
        self._sesion: dict[str, dict[str, Any]] = {}
        self._token = _TokenEntra(self.configuracion.autenticacion) if self.configuracion.autenticacion != "clave" else None

    async def __aenter__(self) -> "AzureOpenAIService":
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=httpx.Timeout(self.settings.request_timeout_seconds))
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._sesion.clear()
        if self._owns_client and self._client is not None:
            await self._client.aclose()
            self._client = None

    @property
    def http(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError("Usa AzureOpenAIService dentro de un contexto asíncrono.")
        return self._client

    def set_deadline(self, deadline: float) -> None:
        self._deadline = deadline

    # --- Compatibilidad con OpenCodeClient -----------------------------------------------------------------
    async def server_info(self) -> dict[str, Any]:
        return {"version": None, "motor": PROVEEDOR, "endpoint": urlsplit(self.configuracion.endpoint).hostname}

    def _selected_agent(self, agent_id: AgentId | str | None) -> str:
        requested = self.agent_id if agent_id is None else str(agent_id)
        if requested != self.agent_id:
            raise OpenCodeClientError("OPENCODE_INCOMPATIBLE", "La invocación solicitó un agente distinto al configurado en este cliente.")
        return self.agent_id

    async def verify_agent(self, agent_id: AgentId | str | None = None) -> dict[str, Any]:
        """El prompt se lee del archivo local del agente: no hay un servidor que tenga que haberlo cargado."""
        selected = self._selected_agent(agent_id)
        if not getattr(self.prompt, "text", None):
            raise OpenCodeClientError("PROMPT_INVALID", "No se pudo cargar el prompt del agente.")
        return {"id": selected, "permission": [], "model": None}

    @property
    def hay_modelo_liviano(self) -> bool:
        liviano = self.configuracion.modelo_liviano
        return bool(liviano) and liviano != self.configuracion.modelo

    async def select_model(self, agent: Mapping[str, Any] | None = None, *, nivel: str = "principal") -> dict[str, str]:
        modelo = self.configuracion.modelo_liviano if nivel == NIVEL_LIVIANO and self.hay_modelo_liviano else self.configuracion.modelo
        return {"providerID": PROVEEDOR, "id": modelo}

    async def create_session(self, *, title: str, agent_id: AgentId | str | None = None,
                             model: Mapping[str, str] | None = None) -> dict[str, Any]:
        self._selected_agent(agent_id)
        modelo = dict(model or await self.select_model())
        identificador = f"az-{uuid.uuid4().hex[:16]}"
        self._sesion[identificador] = {
            "modelo": modelo["id"], "mensaje": [{"role": "system", "content": self.prompt.text}], "pendiente": False,
        }
        return {"id": identificador, "title": title, "model": modelo}

    async def submit_prompt(self, session_id: str, text: str) -> dict[str, Any]:
        try:
            await verificar_presupuesto()
        except PresupuestoAgotadoError as exc:
            raise OpenCodeClientError("PRESUPUESTO_AGOTADO", str(exc)) from exc
        sesion = self._buscar(session_id)
        sesion["mensaje"].append({"role": "user", "content": text})
        sesion["pendiente"] = True
        return {"id": f"msg-{uuid.uuid4().hex[:12]}", "time": {"created": int(time.time() * 1000)}}

    async def wait_for_assistant(self, session_id: str, *, deadline: float,
                                 after: int | float | str | None = None) -> dict[str, Any]:
        del after
        sesion = self._buscar(session_id)
        if not sesion["pendiente"]:
            raise OpenCodeClientError("OPENCODE_INCOMPATIBLE", "No hay un mensaje pendiente de respuesta.")
        restante = deadline - asyncio.get_running_loop().time()
        if restante <= 0:
            raise OpenCodeClientError("TURN_TIMEOUT", "Se agotó el tiempo del turno.", retryable=True)
        inicio = int(time.time() * 1000)
        datos = await self._completar(sesion, timeout=restante)
        fin = int(time.time() * 1000)
        sesion["pendiente"] = False
        opcion = (datos.get("choices") or [{}])[0]
        mensaje = opcion.get("message") or {}
        texto = mensaje.get("content") or ""
        finalizacion = opcion.get("finish_reason")
        registro = self._registro_consumo(datos, sesion["modelo"], inicio, fin, exitosa=bool(texto.strip()))
        await self._registrar(registro)
        if finalizacion == "content_filter":
            raise OpenCodeClientError("AGENT_OUTPUT_INVALID", "El filtro de contenido de Azure bloqueó la respuesta del modelo.")
        if not texto.strip():
            raise OpenCodeClientError("OPENCODE_INCOMPATIBLE", "El modelo no devolvió texto utilizable.")
        if mensaje.get("tool_calls"):
            raise OpenCodeClientError("OPENCODE_INCOMPATIBLE", "La respuesta incluyó una llamada a herramienta no permitida.")
        sesion["mensaje"].append({"role": "assistant", "content": texto})
        return {"text": texto, "finish": "stop" if finalizacion in (None, "stop") else finalizacion,
                "model": registro["model"], "tokens": registro["tokens"], "cost": None}

    async def interrupt(self, session_id: str) -> bool:
        sesion = self._sesion.get(session_id)
        if sesion is None:
            return False
        sesion["pendiente"] = False
        return True

    async def delete_session(self, session_id: str) -> None:
        self._sesion.pop(session_id, None)

    @asynccontextmanager
    async def session(self, *, title: str, agent_id: AgentId | str | None = None,
                      model: Mapping[str, str] | None = None) -> AsyncIterator[dict[str, Any]]:
        valor = await self.create_session(title=title, agent_id=agent_id, model=model)
        try:
            yield valor
        finally:
            await self.delete_session(valor["id"])

    # --- Azure OpenAI ---------------------------------------------------------------------------------------
    def _buscar(self, session_id: str) -> dict[str, Any]:
        sesion = self._sesion.get(session_id)
        if sesion is None:
            raise OpenCodeClientError("OPENCODE_INCOMPATIBLE", "La sesión del modelo no existe.")
        return sesion

    async def _encabezado(self) -> dict[str, str]:
        if self._token is None:
            return {"api-key": self.configuracion.clave or ""}
        return {"Authorization": f"Bearer {await self._token.obtener()}"}

    async def _completar(self, sesion: Mapping[str, Any], *, timeout: float) -> dict[str, Any]:
        cuerpo = {"model": sesion["modelo"], "messages": list(sesion["mensaje"]), "max_completion_tokens": MAXIMO_TOKEN_SALIDA}
        url = f"{self.configuracion.endpoint}/openai/v1/chat/completions"
        try:
            respuesta = await self.http.post(url, json=cuerpo, headers=await self._encabezado(),
                                             timeout=min(timeout, self.settings.turn_timeout_seconds))
        except httpx.TimeoutException as exc:
            raise OpenCodeClientError("TURN_TIMEOUT", "Azure OpenAI tardó demasiado en responder.", retryable=True) from exc
        except httpx.HTTPError as exc:
            raise OpenCodeClientError("OPENCODE_UNAVAILABLE", "No se pudo conectar con Azure OpenAI.", retryable=True) from exc
        estado = respuesta.status_code
        if estado == 200:
            try:
                return respuesta.json()
            except ValueError as exc:
                raise OpenCodeClientError("OPENCODE_INCOMPATIBLE", "Azure OpenAI devolvió una respuesta no JSON.") from exc
        logger.warning("azure_openai_rechazo", extra={"event": "azure_openai_rechazo", "error_code": f"AZURE_OPENAI_HTTP_{estado}"})
        if estado in (401, 403):
            raise OpenCodeClientError("OPENCODE_AUTH_FAILED", "Azure OpenAI rechazó la autenticación.", status=estado)
        if estado == 404:
            raise OpenCodeClientError("MODEL_UNAVAILABLE", "El despliegue del modelo no existe en Azure OpenAI.", status=estado)
        if estado == 429:
            raise OpenCodeClientError("OPENCODE_RATE_LIMITED", "Azure OpenAI limitó las solicitudes; se reintentará.",
                                      retryable=True, status=estado, retry_at=_retry_at(respuesta))
        if estado == 400 and _es_filtro_contenido(respuesta):
            raise OpenCodeClientError("AGENT_OUTPUT_INVALID", "El filtro de contenido de Azure bloqueó el mensaje.", status=estado)
        if estado == 408 or estado == 504:
            raise OpenCodeClientError("TURN_TIMEOUT", "Azure OpenAI agotó el tiempo de la solicitud.", retryable=True, status=estado)
        if estado >= 500:
            raise OpenCodeClientError("OPENCODE_UNAVAILABLE", "Azure OpenAI no está disponible.", retryable=True, status=estado)
        raise OpenCodeClientError("OPENCODE_INCOMPATIBLE", "Azure OpenAI rechazó la solicitud.", status=estado)

    @staticmethod
    def _registro_consumo(datos: Mapping[str, Any], modelo: str, inicio: int, fin: int, *, exitosa: bool) -> dict[str, Any]:
        """Lo que devuelve Azure, con la forma de un mensaje de OpenCode, para reutilizar el registro de consumo.

        Azure cuenta los tokens en caché dentro de ``prompt_tokens`` y el razonamiento dentro de ``completion_tokens``;
        aquí se separan para no cobrarlos dos veces.
        """
        uso = datos.get("usage") if isinstance(datos.get("usage"), Mapping) else {}
        detalle_entrada = uso.get("prompt_tokens_details") if isinstance(uso.get("prompt_tokens_details"), Mapping) else {}
        detalle_salida = uso.get("completion_tokens_details") if isinstance(uso.get("completion_tokens_details"), Mapping) else {}
        cache = int(detalle_entrada.get("cached_tokens") or 0)
        razonamiento = int(detalle_salida.get("reasoning_tokens") or 0)
        entrada = max(0, int(uso.get("prompt_tokens") or 0) - cache)
        salida = max(0, int(uso.get("completion_tokens") or 0) - razonamiento)
        return {
            "id": str(datos.get("id") or f"az-{uuid.uuid4().hex[:16]}")[:80],
            "type": "assistant",
            "model": {"providerID": PROVEEDOR, "id": modelo},
            "tokens": {"input": entrada, "output": salida, "reasoning": razonamiento, "cache": {"read": cache, "write": 0}},
            "cost": None,
            "time": {"created": inicio, "completed": fin},
            "finish": "stop" if exitosa else "error",
        }

    async def _registrar(self, registro: Mapping[str, Any]) -> None:
        uso = uso_desde_mensaje(registro, precio=precio_configurado(registro["model"]["id"]), agente=self.agent_id)
        if uso is not None:
            await registrar_uso(uso)
