"""El sistema de la HU en curso, para que las herramientas de los agentes busquen solo en ese sistema.

El flujo lo fija antes de llamar a cada agente (``con_sistema``). La sesión MCP lo agrega a cada consulta: el
agente nunca lo escribe ni lo elige, así no puede pedir el glosario, las reglas, las HU ni el código de otro
sistema (mínimo privilegio). Funciona igual con el servidor MCP en otro proceso o en el mismo.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_SISTEMA_EN_CURSO: ContextVar[str | None] = ContextVar("sistema_en_curso", default=None)


def sistema_en_curso() -> str | None:
    return _SISTEMA_EN_CURSO.get()


@contextmanager
def con_sistema(sistema_id: str | None) -> Iterator[None]:
    marca = _SISTEMA_EN_CURSO.set(sistema_id or None)
    try:
        yield
    finally:
        _SISTEMA_EN_CURSO.reset(marca)
