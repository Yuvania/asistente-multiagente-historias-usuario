"""Límites del turno de los agentes: valores seguros y validados."""
import pytest
from pydantic import ValidationError

from agentes.analista.core.configuracion_modelo import ConfiguracionAgente, ModeloError


def test_turn_timeout_setting_must_be_positive_and_no_more_than_five_minutes():
    with pytest.raises(ValidationError):
        ConfiguracionAgente(turn_timeout_seconds=0)
    with pytest.raises(ValidationError):
        ConfiguracionAgente(turn_timeout_seconds=301)
    with pytest.raises(ValidationError):
        ConfiguracionAgente(turn_timeout_seconds=60, conversation_ttl_seconds=60)
    with pytest.raises(ValidationError):
        ConfiguracionAgente(max_conversations=33)


def test_el_error_del_modelo_lleva_solo_el_codigo_y_el_mensaje_seguro():
    error = ModeloError("MODEL_RATE_LIMITED", "Se agotó la cuota del modelo.", retryable=True, status=429)
    assert (error.code, error.retryable, error.status, str(error)) == (
        "MODEL_RATE_LIMITED", True, 429, "Se agotó la cuota del modelo.")
