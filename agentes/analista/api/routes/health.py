"""Health route for the local analyst service."""
from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Request

from agentes.analista.api.sesion import ruta_publica
from agentes.analista.core.models import (
    AlmacenamientoCheck,
    CheckStatus,
    HealthChecks,
    HealthResponse,
    HealthStatus,
    LangfuseCheck,
    McpCheck,
    OpenCodeCheck,
    ToolName,
)
from agentes.analista.core.motor_modelo import motor_modelo
from agentes.analista.core.opencode_client import OpenCodeClient, OpenCodeClientError, OpenCodeSettings
from agentes.analista.core.opencode_compat import is_supported_opencode_version
from agentes.analista.core.prompt_loader import PromptLoadError, load_prompt
from agentes.analista.core.agent_registry import AgentId, allowed_mcp_tools
from agentes.analista.mcp.tools import servidor_del_agente

# Un servidor MCP por agente (salen del registro); cada uno debe exponer exactamente sus herramientas permitidas.
SERVIDOR_POR_ROL = {agent_id: servidor_del_agente(agent_id) for agent_id in AgentId}


logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health", response_model=HealthResponse, dependencies=[ruta_publica])
async def health(request: Request) -> HealthResponse:
    state = request.app.state
    prompt_status = CheckStatus.OK
    restart_required = False
    try:
        current_prompt = load_prompt()
        restart_required = current_prompt.sha256 != state.prompt_snapshot.sha256
        state.restart_required = restart_required
        if restart_required:
            prompt_status = CheckStatus.DEGRADED
    except PromptLoadError:
        current_prompt = state.prompt_snapshot
        prompt_status = CheckStatus.UNAVAILABLE

    settings = getattr(state, "settings", None) or OpenCodeSettings.from_environment()
    configured_provider_id = getattr(settings, "opencode_provider_id", "") or "opencode"
    configured_model_id = getattr(settings, "opencode_model_id", "") or None
    opencode_check = OpenCodeCheck(
        status=CheckStatus.UNAVAILABLE,
        version=None,
        agent=None,
        configured_provider_id=configured_provider_id,
        configured_model_id=configured_model_id,
    )
    if motor_modelo() == "azure":
        opencode_check = _revision_azure_openai(settings, current_prompt)
    else:
        opencode_check = await _revision_opencode(settings, current_prompt, opencode_check)

    # Se verifica el registro de herramientas dentro del mismo proceso: lanzar un proceso hijo en cada
    # consulta de salud consume ~90 MB y agota la memoria del plan gratuito (512 MB).
    mcp_check = McpCheck(status=CheckStatus.UNAVAILABLE, tools=[])
    try:
        coincide = True
        for rol, servidor in SERVIDOR_POR_ROL.items():
            registered = await servidor.list_tools()
            if {tool.name for tool in registered} != set(allowed_mcp_tools(rol)):
                coincide = False
                logger.warning("mcp_servidor_inconsistente", extra={"event": "mcp_servidor_inconsistente", "agent": rol.value})
        if coincide:
            mcp_check = McpCheck(status=CheckStatus.OK, tools=sorted(ToolName))
    except Exception:
        logger.warning("No se pudo verificar el registro de herramientas MCP", exc_info=True)

    observabilidad = state.observability
    langfuse_check = LangfuseCheck(status=CheckStatus(getattr(observabilidad, "langfuse_status", observabilidad.health_status)))
    app_insights_check = LangfuseCheck(status=CheckStatus(getattr(observabilidad, "app_insights_status", "disabled")))
    observabilidad_estado = CheckStatus(observabilidad.health_status)
    documentos = getattr(state, "documentos", None)
    almacenamiento_check = AlmacenamientoCheck(
        status=CheckStatus.OK if documentos is not None and documentos.configurado else CheckStatus.DISABLED)
    checks = HealthChecks(opencode=opencode_check, mcp=mcp_check, langfuse=langfuse_check,
                          app_insights=app_insights_check, almacenamiento=almacenamiento_check)
    if prompt_status == CheckStatus.UNAVAILABLE or opencode_check.status == CheckStatus.UNAVAILABLE or mcp_check.status == CheckStatus.UNAVAILABLE:
        status = HealthStatus.UNAVAILABLE
    elif restart_required or observabilidad_estado != CheckStatus.OK:
        status = HealthStatus.DEGRADED
    else:
        status = HealthStatus.READY

    return HealthResponse(
        status=status,
        checked_at=datetime.now(UTC),
        backend_version="1.0.0",
        timeout_seconds=state.settings.turn_timeout_seconds,
        message_limit=state.settings.message_limit,
        prompt_version=current_prompt.version,
        prompt_hash=current_prompt.sha256,
        restart_required=restart_required,
        checks=checks,
    )


def _revision_azure_openai(settings: Any, prompt: Any) -> OpenCodeCheck:
    """Motor azure: se revisa la configuración sin llamar al modelo (cada consulta de salud costaría tokens)."""
    from agentes.analista.core.azure_openai_service import AzureOpenAIService, ConfiguracionAzureOpenAI
    from agentes.metricas.registro_consumo import precio_configurado

    configuracion = ConfiguracionAzureOpenAI.desde_entorno()
    try:
        AzureOpenAIService(settings=settings, prompt=prompt, configuracion=configuracion)
    except OpenCodeClientError as exc:
        return OpenCodeCheck(status=CheckStatus.UNAVAILABLE, version="azure-openai-v1", agent=None,
                             configured_provider_id="azure", configured_model_id=configuracion.modelo or None,
                             rejection_code=exc.code, rejection_reason=str(exc))
    aviso = None if precio_configurado(configuracion.modelo) else (
        "Sin MODELO_PRECIO_USD para el modelo: el costo no se suma a los topes de gasto.")
    return OpenCodeCheck(status=CheckStatus.OK, version="azure-openai-v1", agent="analista",
                         configured_provider_id="azure", configured_model_id=configuracion.modelo,
                         selected_provider_id="azure", selected_model_id=configuracion.modelo,
                         rejection_reason=aviso)


async def _revision_opencode(settings: Any, current_prompt: Any, opencode_check: OpenCodeCheck) -> OpenCodeCheck:
    """Motor opencode: versión del servidor, agente cargado con su prompt y modelo disponible."""
    configured_provider_id = getattr(settings, "opencode_provider_id", "") or "opencode"
    configured_model_id = getattr(settings, "opencode_model_id", "") or None
    server_version: str | None = None
    verified_agent: str | None = None
    try:
        async with OpenCodeClient(settings=settings, prompt=current_prompt) as client:
            info = await client.server_info()
            candidate_version = info.get("version")
            server_version = candidate_version if isinstance(candidate_version, str) else None
            if not is_supported_opencode_version(candidate_version):
                raise OpenCodeClientError("OPENCODE_INCOMPATIBLE", "La versión de OpenCode no es compatible.")
            agent = await client.verify_agent("analista")
            verified_agent = "analista"
            model = await client.select_model(agent)
            opencode_check = OpenCodeCheck(
                status=CheckStatus.OK,
                version=info["version"],
                agent="analista",
                configured_provider_id=configured_provider_id,
                configured_model_id=configured_model_id,
                selected_provider_id=model["providerID"],
                selected_model_id=model["id"],
            )
    except OpenCodeClientError as exc:
        opencode_check = OpenCodeCheck(
            status=CheckStatus.UNAVAILABLE,
            version=server_version,
            agent=verified_agent,
            configured_provider_id=configured_provider_id,
            configured_model_id=configured_model_id,
            rejection_code=exc.code,
            rejection_reason=str(exc),
        )
    return opencode_check
