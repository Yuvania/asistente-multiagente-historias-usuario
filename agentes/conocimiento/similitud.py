"""Similitud por significado entre textos cortos, con el mismo modelo de embeddings del conocimiento (Azure OpenAI).

Se usa para detectar que el Analista vuelve a reportar, con otras palabras, un punto que Negocio ya
respondió. Todos los textos se envían en una sola llamada por turno. Si el proveedor no está configurado,
falla o tarda demasiado, devuelve ``None`` y quien llama decide sin similitud.
"""
from __future__ import annotations

import logging
import math
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturoTimeoutError

logger = logging.getLogger(__name__)

TIEMPO_MAXIMO_SEGUNDOS = 8.0
_ejecutor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="similitud")

Vectorizador = Callable[[list[str]], list[list[float]]]


def _coseno(primero: Sequence[float], segundo: Sequence[float]) -> float:
    producto = sum(a * b for a, b in zip(primero, segundo))
    norma = math.sqrt(sum(a * a for a in primero)) * math.sqrt(sum(b * b for b in segundo))
    return producto / norma if norma else 0.0


def _vectorizar(
    texto: list[str], vectorizador: Vectorizador | None, tiempo_maximo: float,
) -> list[list[float]] | None:
    """Embeddings de todos los textos en una llamada; ``None`` si no se pudieron obtener (ya registrado)."""
    if vectorizador is None:
        from .proveedor import crear_vectorizador

        vectorizador = crear_vectorizador()
        if vectorizador is None:
            logger.info("Similitud no disponible: faltan las claves del proveedor de conocimiento.")
            return None
    try:
        vector = _ejecutor.submit(vectorizador, texto).result(timeout=tiempo_maximo)
    except FuturoTimeoutError:
        logger.warning("Similitud no disponible: los embeddings tardaron más de %.1f s.", tiempo_maximo)
        return None
    except Exception as exc:  # El servicio externo puede fallar de muchas formas; se registra y se sigue sin similitud.
        logger.warning("Similitud no disponible: %s", type(exc).__name__)
        return None
    if len(vector) != len(texto):
        logger.warning("Similitud no disponible: los embeddings devolvieron %d vectores para %d textos.", len(vector), len(texto))
        return None
    return vector


def similitud_por_referencia(
    texto: str,
    lista_referencia: Sequence[str],
    *,
    vectorizador: Vectorizador | None = None,
    tiempo_maximo: float = TIEMPO_MAXIMO_SEGUNDOS,
) -> list[float] | None:
    """Similitud (coseno) del texto contra cada referencia, en el mismo orden; ``None`` si no se pudo medir."""
    if not lista_referencia:
        return []
    vector = _vectorizar([texto, *lista_referencia], vectorizador, tiempo_maximo)
    if vector is None:
        return None
    return [_coseno(vector[0], referencia) for referencia in vector[1:]]


def similitud_maxima(
    lista_punto: Sequence[str],
    lista_referencia: Sequence[str],
    *,
    vectorizador: Vectorizador | None = None,
    tiempo_maximo: float = TIEMPO_MAXIMO_SEGUNDOS,
) -> list[float] | None:
    """Para cada punto, la similitud más alta (coseno) contra las referencias; ``None`` si no se pudo medir."""
    if not lista_punto:
        return []
    if not lista_referencia:
        return [0.0] * len(lista_punto)
    texto = [*lista_punto, *lista_referencia]
    vector = _vectorizar(texto, vectorizador, tiempo_maximo)
    if vector is None:
        return None
    vector_punto, vector_referencia = vector[: len(lista_punto)], vector[len(lista_punto):]
    return [max(_coseno(punto, referencia) for referencia in vector_referencia) for punto in vector_punto]
