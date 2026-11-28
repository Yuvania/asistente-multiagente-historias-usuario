"""Escalado por baja confianza: el agente declara qué tan seguro está y el backend decide si una persona revisa.

Flujo de 4 pasos (lámina «El diseño del escalado por baja confianza»):

1. **Confianza baja.** Cada agente devuelve ``confianza`` (de 0 a 1) y ``motivo_confianza``. El umbral es un
   parámetro de diseño por agente (``umbral_confianza`` en su ``definicion.py``; se puede cambiar con
   ``CONFIANZA_UMBRAL_<AGENTE>``, por ejemplo ``CONFIANZA_UMBRAL_REDACTOR_REVISOR=0.95``).
2. **El agente declina y explica el motivo.** El motivo llega tal cual a la persona; el agente no inventa.
3. **Alerta al humano responsable.** Si lo que sigue es otro agente, el flujo se pausa (``baja_confianza``) y la
   persona decide: continuar, repetir el paso o terminar en modo manual. Si lo que sigue ya es una persona
   (Negocio, el Product Owner, la decisión del cambio), no se agrega otra pausa: la alerta se muestra en esa misma
   decisión.
4. **Registro para mejora continua.** Cada evaluación queda en ``evaluacion_confianza`` (agente, confianza,
   umbral y la decisión de la persona), sin el texto del motivo; se ve en Mantenimiento › Observabilidad.

Si el modelo no informa su confianza, no se pausa (no hay dato) y queda registrado como «sin dato».
"""
from __future__ import annotations

import logging
import os
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from agentes.analista.core.models import DESCRIPCION_CONFIANZA, DESCRIPCION_MOTIVO
from agentes.equipo import obtener_definicion
from agentes.metricas.metricas_service import NOMBRE_AGENTE
from agentes.metricas.registro_consumo import (
    DECISION_EN_PERSONA, DecisionConfianzaPersona, EvaluacionConfianza, registrar_confianza,
    registrar_decision_confianza,
)

logger = logging.getLogger(__name__)

UMBRAL_PREDETERMINADO = 0.8


class DecisionConfianza(StrEnum):
    CONTINUAR = "continuar"
    REPETIR = "repetir"
    MANUAL = "manual"


class ConfianzaDecisionSubmission(BaseModel):
    """Lo que decide la persona cuando un agente tiene baja confianza."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    decision: DecisionConfianza
    nota: str | None = Field(default=None, max_length=500)

    @field_validator("nota")
    @classmethod
    def limpiar_nota(cls, valor: str | None) -> str | None:
        return valor or None


class AlertaConfianza(BaseModel):
    """Lo que ve la persona: qué agente, con qué confianza, contra qué umbral y por qué."""

    model_config = ConfigDict(extra="forbid")

    agente: str = Field(max_length=40)
    nombre: str = Field(max_length=80)
    confianza: float = Field(ge=0, le=1)
    umbral: float = Field(ge=0, le=1)
    motivo: str = Field(max_length=400)
    pausa: bool = False


def umbral_de(agente: str) -> float:
    """Umbral del agente: su definición, o la variable ``CONFIANZA_UMBRAL_<AGENTE>`` si está configurada."""
    variable = f"CONFIANZA_UMBRAL_{agente.upper()}"
    valor = os.environ.get(variable, "").strip().replace(",", ".")
    if valor:
        try:
            return min(1.0, max(0.0, float(valor)))
        except ValueError:
            logger.warning("umbral_confianza_invalido", extra={"event": "umbral_confianza_invalido", "variable": variable})
    try:
        return obtener_definicion(agente).umbral_confianza
    except KeyError:
        return UMBRAL_PREDETERMINADO


def nombre_de(agente: str) -> str:
    return NOMBRE_AGENTE.get(agente, agente)


async def evaluar(agente: str, salida: Any, *, pausa: bool) -> dict[str, Any] | None:
    """Paso 1: compara la confianza del agente con su umbral y registra la evaluación.

    Devuelve la alerta (agente, nombre, confianza, umbral, motivo y si pausa el flujo) o ``None`` si la confianza
    alcanza el umbral o el agente no la informó.
    """
    confianza = getattr(salida, "confianza", None)
    if confianza is None and isinstance(salida, dict):
        confianza = salida.get("confianza")
    motivo = getattr(salida, "motivo_confianza", None) if not isinstance(salida, dict) else salida.get("motivo_confianza")
    umbral = umbral_de(agente)
    baja = confianza is not None and float(confianza) < umbral
    await registrar_confianza(EvaluacionConfianza(
        agente=agente, confianza=None if confianza is None else float(confianza), umbral=umbral, baja=baja,
        pausa=baja and pausa,
        # Sin pausa, la alerta la revisa la persona que decide el paso siguiente (Negocio o el PO).
        decision=DECISION_EN_PERSONA if baja and not pausa else None,
    ))
    if not baja:
        return None
    logger.info("confianza_baja", extra={"event": "confianza_baja", "agent": agente, "pausa": pausa})
    return {
        "agente": agente,
        "nombre": nombre_de(agente),
        "confianza": round(float(confianza), 2),
        "umbral": umbral,
        "motivo": (motivo or "El agente no explicó el motivo.").strip()[:400],
        "pausa": pausa,
    }


async def registrar_decision(agente: str, decision: DecisionConfianza) -> None:
    """Paso 4: la decisión de la persona queda junto a la evaluación, para la mejora continua."""
    await registrar_decision_confianza(DecisionConfianzaPersona(agente=agente, decision=decision.value))


def reemplazar_alerta(lista: list[dict[str, Any]] | None, agente: str, alerta: dict[str, Any] | None) -> list[dict[str, Any]]:
    """La alerta más reciente de cada agente reemplaza a la anterior (por ejemplo, al repetir el paso)."""
    resultado = [item for item in (lista or []) if item.get("agente") != agente]
    return [*resultado, alerta] if alerta else resultado


__all__ = [
    "AlertaConfianza", "ConfianzaDecisionSubmission", "DESCRIPCION_CONFIANZA", "DESCRIPCION_MOTIVO", "DecisionConfianza",
    "UMBRAL_PREDETERMINADO", "evaluar", "nombre_de", "registrar_decision", "reemplazar_alerta", "umbral_de",
]
