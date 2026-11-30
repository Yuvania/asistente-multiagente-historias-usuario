"""Telemetría a Application Insights con un servidor falso: forma de los elementos, correlación y sin contenido."""
from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from agentes.analista.core.app_insights_service import (
    AppInsightsService,
    duracion_texto,
    id_operacion,
    leer_cadena_conexion,
)
from agentes.analista.core.observability import Observability
from agentes.metricas.metricas_service import MetricasService
from agentes.metricas.registro_consumo import ContextoConsumo, UsoModelo, contexto_consumo

CLAVE = "00000000-0000-0000-0000-000000000abc"
CADENA = f"InstrumentationKey={CLAVE};IngestionEndpoint=https://eastus-8.in.applicationinsights.azure.com/;LiveEndpoint=https://x"


class IngestaFalsa:
    def __init__(self, estado: int = 200) -> None:
        self.estado = estado
        self.elemento: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v2/track"
        lote = json.loads(request.content)
        self.elemento.extend(lote)
        return httpx.Response(self.estado, json={"itemsReceived": len(lote), "itemsAccepted": len(lote), "errors": []})


def _servicio(ingesta: IngestaFalsa) -> AppInsightsService:
    clave, endpoint = leer_cadena_conexion(CADENA)
    return AppInsightsService(clave, endpoint, transporte=httpx.MockTransport(ingesta), iniciar_hilo=False)


def test_lee_la_cadena_de_conexion_y_rechaza_una_invalida():
    assert leer_cadena_conexion(CADENA) == (CLAVE, "https://eastus-8.in.applicationinsights.azure.com")
    assert leer_cadena_conexion("InstrumentationKey=no-es-un-guid") is None
    assert leer_cadena_conexion(f"InstrumentationKey={CLAVE};IngestionEndpoint=http://inseguro") is None


def test_sin_variable_no_se_activa(monkeypatch):
    monkeypatch.delenv("APPLICATIONINSIGHTS_CONNECTION_STRING", raising=False)
    assert AppInsightsService.desde_entorno() is None
    monkeypatch.setenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "basura")
    assert AppInsightsService.desde_entorno() is None


def test_duracion_en_formato_de_application_insights():
    assert duracion_texto(1234) == "0.00:00:01.2340000"
    assert duracion_texto(90_061_005) == "1.01:01:01.0050000"


def test_turno_y_operacion_hija_quedan_correlacionados_en_la_historia():
    ingesta = IngestaFalsa()
    observabilidad = Observability(insights=_servicio(ingesta))
    with contexto_consumo(workflow_id="flujo-1", historia_id="hu-9", modo="creacion"):
        turno = observabilidad.start_turn(conversation_id="c", request_id="r", turn_id="t")
        paso = turno.operation(kind="tool", name="buscar_glosario", metadata={"agent_id": "analista"})
        paso.finish(status="ok")
        turno.finish(status="ready", metadata={"agent_id": "analista"})
    assert observabilidad.insights.enviar_pendiente() == 2
    dependencia, solicitud = ingesta.elemento
    assert solicitud["data"]["baseType"] == "RequestData" and dependencia["data"]["baseType"] == "RemoteDependencyData"
    assert solicitud["iKey"] == CLAVE
    operacion = id_operacion("flujo-1")
    assert solicitud["tags"]["ai.operation.id"] == operacion == dependencia["tags"]["ai.operation.id"]
    assert dependencia["tags"]["ai.operation.parentId"] == solicitud["data"]["baseData"]["id"]
    assert solicitud["tags"]["ai.session.id"] == "hu-9"
    assert solicitud["tags"]["ai.operation.name"] == "historia-creacion"
    assert dependencia["data"]["baseData"]["name"] == "buscar_glosario"
    assert solicitud["data"]["baseData"]["success"] is True
    assert solicitud["data"]["baseData"]["properties"]["agent_id"] == "analista"


def test_un_error_queda_como_fallo_con_su_codigo():
    ingesta = IngestaFalsa()
    observabilidad = Observability(insights=_servicio(ingesta))
    turno = observabilidad.start_turn(conversation_id="c", request_id="r", turn_id="t")
    turno.finish(status="error", error_code="AGENT_TIMEOUT")
    observabilidad.insights.enviar_pendiente()
    base = ingesta.elemento[0]["data"]["baseData"]
    assert base["success"] is False and base["responseCode"] == "AGENT_TIMEOUT"


def test_el_consumo_del_modelo_va_con_tokens_y_costo_sin_contenido():
    ingesta = IngestaFalsa()
    observabilidad = Observability(insights=_servicio(ingesta))

    class Repositorio:
        def guardar(self, uso, contexto):
            return True

    metricas = MetricasService(Repositorio(), observability=observabilidad)
    uso = UsoModelo(mensaje_id="m-1", agente="analista", proveedor="opencode-go", modelo="glm-5.3",
                    tokens_entrada=1000, tokens_salida=200, tokens_razonamiento=50, tokens_cache_lectura=10,
                    tokens_cache_escritura=0, costo_usd=0.012, costo_origen="tarifa", duracion_ms=2500, exitosa=True)
    asyncio.run(metricas.registrar(uso, ContextoConsumo(workflow_id="flujo-1", historia_id="hu-9", modo="creacion")))
    observabilidad.insights.enviar_pendiente()
    elemento = ingesta.elemento[0]
    base = elemento["data"]["baseData"]
    assert base["type"] == "LLM" and base["name"] == "modelo-analista" and base["target"] == "glm-5.3"
    assert base["measurements"]["tokens_entrada"] == 1000 and base["measurements"]["costo_usd"] == pytest.approx(0.012)
    assert elemento["tags"]["ai.operation.id"] == id_operacion("flujo-1")
    assert elemento["tags"]["ai.session.id"] == "hu-9"


def test_un_fallo_de_envio_marca_degradado_y_no_lanza():
    ingesta = IngestaFalsa(estado=400)
    servicio = _servicio(ingesta)
    observabilidad = Observability(insights=servicio)
    observabilidad.start_turn(conversation_id="c", request_id="r", turn_id="t").finish(status="ready")
    assert servicio.enviar_pendiente() == 0
    assert observabilidad.app_insights_status == "degraded" and observabilidad.health_status == "degraded"


def test_estado_de_salud_combinado():
    assert Observability().health_status == "disabled"
    assert Observability(insights=_servicio(IngestaFalsa())).health_status == "ok"
    assert Observability(insights=_servicio(IngestaFalsa())).langfuse_status == "disabled"


def test_precio_configurado_para_un_despliegue_de_azure(monkeypatch):
    from agentes.analista.core.opencode_client import _tiene_precio
    from agentes.metricas.registro_consumo import estimar_costo, precio_configurado

    monkeypatch.setenv("MODELO_PRECIO_USD", '{"gpt-5-mini": {"input": 0.25, "output": 2.0, "cache": {"read": 0.025}}}')
    precio = precio_configurado("gpt-5-mini")
    assert precio["input"] == 0.25 and precio_configurado("otro") is None
    tokens = {"entrada": 1_000_000, "salida": 100_000, "razonamiento": 0, "cache_lectura": 0, "cache_escritura": 0}
    assert estimar_costo(tokens, precio) == pytest.approx(0.45)
    assert _tiene_precio(precio) and not _tiene_precio({"input": 0, "output": 0}) and not _tiene_precio(None)
    monkeypatch.setenv("MODELO_PRECIO_USD", "no es json")
    assert precio_configurado("gpt-5-mini") is None
