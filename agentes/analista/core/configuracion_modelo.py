"""Configuración común de los turnos de los agentes y el error público del modelo.

Los agentes hablan directo con Azure OpenAI (``AzureOpenAIService``). Aquí quedan los límites del turno (tiempo,
largo del mensaje, conversaciones abiertas), los niveles del model router y ``ModeloError``, el error seguro que
la API traduce a un código público.
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Model router: cada agente declara si le basta un modelo liviano o necesita el principal (definicion.py).
NIVEL_LIVIANO = "liviano"
NIVEL_PRINCIPAL = "principal"


class ConfiguracionAgente(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    request_timeout_seconds: float = 90.0
    turn_timeout_seconds: float = Field(default=90.0, gt=0, le=300)
    message_limit: int = 4000
    conversation_ttl_seconds: int = Field(default=1800, gt=0)
    max_conversations: int = Field(default=32, ge=1, le=32)

    @model_validator(mode="after")
    def validate_lifecycle_limits(self) -> "ConfiguracionAgente":
        if self.conversation_ttl_seconds <= self.turn_timeout_seconds:
            raise ValueError("El TTL de conversación debe superar el deadline total del turno.")
        return self

    @classmethod
    def from_environment(cls) -> "ConfiguracionAgente":
        return cls(
            request_timeout_seconds=float(_read_env_value("ANALISTA_REQUEST_TIMEOUT_SECONDS", "90")),
            turn_timeout_seconds=float(_read_env_value("ANALISTA_TURN_TIMEOUT_SECONDS", "90")),
            message_limit=int(_read_env_value("ANALISTA_MESSAGE_MAX_CHARS", "4000")),
            conversation_ttl_seconds=int(_read_env_value("ANALISTA_CONVERSATION_TTL_SECONDS", "1800")),
            max_conversations=int(_read_env_value("ANALISTA_MAX_CONVERSATIONS", "32")),
        )


def _read_env_value(name: str, default: str) -> str:
    """Lee la variable del entorno o, en local, del archivo .env (sin exponer nunca su valor)."""
    value = os.environ.get(name)
    if value is not None:
        return value
    env_path = PROJECT_ROOT / ".env"
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            key, separator, raw_value = line.partition("=")
            if separator and key.strip() == name:
                value = raw_value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                return value
    except (OSError, UnicodeError):
        pass
    return default


class ModeloError(RuntimeError):
    """Error seguro del modelo, para traducirlo a un código público (sin contenido ni credenciales)."""

    def __init__(
        self, code: str, message: str, *, retryable: bool = False, status: int | None = None,
        retry_at: datetime | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable
        self.status = status
        self.retry_at = retry_at


CODIGO_CONTENIDO_BLOQUEADO = "CONTENIDO_BLOQUEADO"
MENSAJE_CONTENIDO_BLOQUEADO = (
    "El filtro de seguridad de Azure bloqueó el texto: trae instrucciones que intentan cambiar el comportamiento "
    "de los agentes o pedir información interna. Quite esas instrucciones y vuelva a enviarlo; repetir el mismo "
    "texto se bloqueará otra vez."
)


def es_contenido_bloqueado(exc: BaseException | None) -> bool:
    """True si el filtro de contenido de Azure bloqueó el texto, aunque otro error lo envuelva."""
    vistos: set[int] = set()
    while exc is not None and id(exc) not in vistos:
        vistos.add(id(exc))
        codigo = getattr(exc, "code", None)
        if str(getattr(codigo, "value", codigo)) == CODIGO_CONTENIDO_BLOQUEADO:
            return True
        exc = exc.__cause__ or exc.__context__
    return False
