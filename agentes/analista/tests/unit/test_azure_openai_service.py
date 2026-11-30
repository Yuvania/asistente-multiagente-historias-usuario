"""Cliente directo a Azure OpenAI con un servidor falso: misma interfaz que OpenCode, consumo, topes y errores."""
from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from agentes.analista.core import motor_modelo
from agentes.analista.core.agent_registry import AgentId
from agentes.analista.core.azure_openai_service import AzureOpenAIService, ConfiguracionAzureOpenAI, _TokenEntra
from agentes.analista.core.opencode_client import NIVEL_LIVIANO, OpenCodeClient, OpenCodeClientError
from agentes.metricas.registro_consumo import AcumuladorConsumo, agregar_registrador, quitar_registrador

ENDPOINT = "https://historias-usuario-openai.openai.azure.com"


def _configuracion(**cambio) -> ConfiguracionAzureOpenAI:
    valor = {"endpoint": ENDPOINT, "modelo": "gpt-5-mini", "modelo_liviano": "gpt-5-nano", "clave": "clave-azure"}
    valor.update(cambio)
    return ConfiguracionAzureOpenAI(**valor)


class AzureFalso:
    def __init__(self, *, estado: int = 200, cuerpo: dict | None = None, encabezado: dict | None = None) -> None:
        self.estado = estado
        self.cuerpo = cuerpo
        self.encabezado = encabezado or {}
        self.solicitud: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.solicitud.append(request)
        assert request.url.path == "/openai/v1/chat/completions"
        if self.estado != 200:
            return httpx.Response(self.estado, headers=self.encabezado, json=self.cuerpo or {"error": {"code": "x"}})
        datos = json.loads(request.content)
        return httpx.Response(200, json=self.cuerpo or {
            "id": "chatcmpl-1", "model": datos["model"],
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": '{"ok": true}'}}],
            "usage": {"prompt_tokens": 1200, "completion_tokens": 300,
                      "prompt_tokens_details": {"cached_tokens": 200},
                      "completion_tokens_details": {"reasoning_tokens": 100}},
        })


def _cliente(falso: AzureFalso, **cambio) -> AzureOpenAIService:
    return AzureOpenAIService(client=httpx.AsyncClient(transport=httpx.MockTransport(falso)), agent_id=AgentId.ANALYST,
                              configuracion=_configuracion(**cambio))


async def _turno(cliente: AzureOpenAIService, texto: str = "Analiza esta HU", *, nivel: str = "principal") -> dict:
    async with cliente:
        cliente.set_deadline(asyncio.get_running_loop().time() + 30)
        agente = await cliente.verify_agent("analista")
        modelo = await cliente.select_model(agente, nivel=nivel)
        async with cliente.session(title="prueba", model=modelo) as sesion:
            admision = await cliente.submit_prompt(sesion["id"], texto)
            return await cliente.wait_for_assistant(sesion["id"], deadline=asyncio.get_running_loop().time() + 30,
                                                    after=admision["time"]["created"])


@pytest.fixture
def consumo():
    acumulador = AcumuladorConsumo()
    agregar_registrador(acumulador)
    yield acumulador
    quitar_registrador(acumulador)


def test_un_turno_completo_con_el_prompt_del_agente_como_sistema(consumo, monkeypatch):
    monkeypatch.setenv("MODELO_PRECIO_USD", '{"gpt-5-mini": {"input": 0.25, "output": 2.0, "cache": {"read": 0.025}}}')
    falso = AzureFalso()
    respuesta = asyncio.run(_turno(_cliente(falso)))
    assert respuesta["text"] == '{"ok": true}' and respuesta["finish"] == "stop"
    cuerpo = json.loads(falso.solicitud[0].content)
    assert cuerpo["model"] == "gpt-5-mini" and "tools" not in cuerpo
    assert cuerpo["messages"][0]["role"] == "system" and cuerpo["messages"][0]["content"].strip()
    assert cuerpo["messages"][1] == {"role": "user", "content": "Analiza esta HU"}
    assert falso.solicitud[0].headers["api-key"] == "clave-azure"
    uso = consumo.lista_uso[0]
    assert (uso.tokens_entrada, uso.tokens_cache_lectura, uso.tokens_salida, uso.tokens_razonamiento) == (1000, 200, 200, 100)
    assert uso.proveedor == "azure" and uso.modelo == "gpt-5-mini" and uso.agente == "analista"
    # 1000 × 0,25 + (200 + 100) × 2,0 + 200 × 0,025, por millón de tokens.
    assert uso.costo_usd == pytest.approx((1000 * 0.25 + 300 * 2.0 + 200 * 0.025) / 1_000_000)
    assert uso.costo_origen == "estimado"


def test_el_modelo_liviano_se_usa_cuando_el_agente_lo_pide():
    falso = AzureFalso()
    asyncio.run(_turno(_cliente(falso), nivel=NIVEL_LIVIANO))
    assert json.loads(falso.solicitud[0].content)["model"] == "gpt-5-nano"
    sin_liviano = _cliente(AzureFalso(), modelo_liviano="")
    assert not sin_liviano.hay_modelo_liviano


def test_la_conversacion_conserva_el_historial_para_la_correccion():
    falso = AzureFalso()

    async def dos_turnos():
        cliente = _cliente(falso)
        async with cliente:
            async with cliente.session(title="t", model=await cliente.select_model()) as sesion:
                await cliente.submit_prompt(sesion["id"], "primero")
                await cliente.wait_for_assistant(sesion["id"], deadline=asyncio.get_running_loop().time() + 30)
                await cliente.submit_prompt(sesion["id"], "corrige")
                await cliente.wait_for_assistant(sesion["id"], deadline=asyncio.get_running_loop().time() + 30)

    asyncio.run(dos_turnos())
    roles = [mensaje["role"] for mensaje in json.loads(falso.solicitud[1].content)["messages"]]
    assert roles == ["system", "user", "assistant", "user"]


def test_el_tope_de_gasto_detiene_antes_de_llamar_al_modelo(monkeypatch):
    from agentes.metricas import registro_consumo

    async def agotado():
        raise registro_consumo.PresupuestoAgotadoError("historia", 1.0, 1.02)

    monkeypatch.setattr("agentes.analista.core.azure_openai_service.verificar_presupuesto", agotado)
    falso = AzureFalso()
    with pytest.raises(OpenCodeClientError) as error:
        asyncio.run(_turno(_cliente(falso)))
    assert error.value.code == "PRESUPUESTO_AGOTADO" and not falso.solicitud


@pytest.mark.parametrize(("estado", "cuerpo", "codigo"), [
    (401, None, "OPENCODE_AUTH_FAILED"),
    (404, None, "MODEL_UNAVAILABLE"),
    (429, None, "OPENCODE_RATE_LIMITED"),
    (400, {"error": {"code": "content_filter", "message": "texto del usuario"}}, "AGENT_OUTPUT_INVALID"),
    (500, None, "OPENCODE_UNAVAILABLE"),
])
def test_errores_de_azure_con_los_mismos_codigos_que_opencode(estado, cuerpo, codigo):
    falso = AzureFalso(estado=estado, cuerpo=cuerpo, encabezado={"retry-after": "7"})
    with pytest.raises(OpenCodeClientError) as error:
        asyncio.run(_turno(_cliente(falso)))
    assert error.value.code == codigo
    assert "texto del usuario" not in str(error.value)
    if estado == 429:
        assert error.value.retryable and error.value.retry_at is not None


def test_respuesta_filtrada_por_contenido():
    falso = AzureFalso(cuerpo={"id": "c", "choices": [{"finish_reason": "content_filter", "message": {"content": "x"}}],
                               "usage": {"prompt_tokens": 10, "completion_tokens": 1}})
    with pytest.raises(OpenCodeClientError) as error:
        asyncio.run(_turno(_cliente(falso)))
    assert error.value.code == "AGENT_OUTPUT_INVALID"


def test_autenticacion_con_entra_sin_clave_de_api(monkeypatch):
    monkeypatch.setattr(_TokenEntra, "_cache", {})
    monkeypatch.setattr(_TokenEntra, "_pedir", lambda self: ("token-entra", 9_999_999_999.0))
    falso = AzureFalso()
    asyncio.run(_turno(_cliente(falso, autenticacion="entra", clave=None)))
    assert falso.solicitud[0].headers["Authorization"] == "Bearer token-entra"
    assert "api-key" not in falso.solicitud[0].headers


@pytest.mark.parametrize("cambio", [{"endpoint": "http://inseguro"}, {"modelo": ""}, {"clave": None},
                                    {"autenticacion": "otra"}])
def test_configuracion_incompleta_no_construye_el_cliente(cambio):
    with pytest.raises(OpenCodeClientError):
        AzureOpenAIService(configuracion=_configuracion(**cambio))


def test_la_configuracion_no_muestra_la_clave():
    assert "clave-azure" not in repr(_configuracion())


def test_seleccion_del_motor(monkeypatch):
    monkeypatch.delenv("MOTOR_MODELO", raising=False)
    assert motor_modelo.cliente_modelo(OpenCodeClient) is OpenCodeClient
    monkeypatch.setenv("MOTOR_MODELO", "azure")
    assert motor_modelo.cliente_modelo(OpenCodeClient) is AzureOpenAIService
    monkeypatch.setenv("MOTOR_MODELO", "otro")
    assert motor_modelo.motor_modelo() == "opencode"


def test_la_salud_con_motor_azure_no_llama_al_modelo(monkeypatch):
    from agentes.analista.api.routes.health import _revision_azure_openai
    from agentes.analista.core.opencode_client import OpenCodeSettings

    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", ENDPOINT)
    monkeypatch.setenv("AZURE_OPENAI_MODELO", "gpt-5-mini")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "clave-azure")
    monkeypatch.delenv("MODELO_PRECIO_USD", raising=False)
    revision = _revision_azure_openai(OpenCodeSettings(), None)
    assert revision.status.value == "ok" and revision.selected_model_id == "gpt-5-mini"
    assert "MODELO_PRECIO_USD" in (revision.rejection_reason or "")
    monkeypatch.delenv("AZURE_OPENAI_API_KEY")
    assert _revision_azure_openai(OpenCodeSettings(), None).status.value == "unavailable"
