"""Aviso de HU duplicada: compara el requerimiento nuevo con las HU del mismo sistema por significado (embeddings).

Lo decide el backend, no el modelo, y nunca bloquea: si una HU se parece mucho, el Paso 2 avisa «Ya existe HU-…
con este requerimiento» y la persona decide si sigue, pide un cambio sobre la aprobada o retoma la que está en
proceso.

- Solo se compara dentro del sistema de la HU (una HU de otro sistema nunca es la misma): las aprobadas más
  recientes y las que se están redactando (para que dos personas no escriban la misma a la vez), en una sola
  llamada de embeddings.
- El umbral se ajusta con ``HU_PARECIDA_SIMILITUD_MINIMA`` (coseno, 0 a 1). Cada medición queda en el log
  (``hu_parecida_medida``) con el puntaje, nunca con el texto, para calibrarlo con datos reales.
- Si no hay embeddings configurados o fallan, no se avisa nada y el flujo sigue igual.
"""
from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from agentes.conocimiento.similitud import Vectorizador, similitud_por_referencia

logger = logging.getLogger(__name__)

UMBRAL_PREDETERMINADO = 0.80
MAXIMO_HU_COMPARADA = 100


def umbral() -> float:
    valor = os.environ.get("HU_PARECIDA_SIMILITUD_MINIMA", "").strip()
    if not valor:
        return UMBRAL_PREDETERMINADO
    try:
        numero = float(valor)
    except ValueError:
        logger.warning("HU_PARECIDA_SIMILITUD_MINIMA no es un número; se usa %.2f.", UMBRAL_PREDETERMINADO)
        return UMBRAL_PREDETERMINADO
    return min(max(numero, 0.0), 1.0)


def _historia(valor: Any) -> Mapping[str, Any]:
    if isinstance(valor, Mapping):
        return valor
    try:
        dato = json.loads(valor or "{}")
    except (TypeError, ValueError):
        logger.info("hu_parecida_historia_ilegible")
        return {}
    return dato if isinstance(dato, Mapping) else {}


def texto_hu(hu: Mapping[str, Any]) -> str:
    """Lo que dice la HU: título, requerimiento original y el «quiero» de la historia."""
    quiero = str(_historia(hu.get("historia")).get("iWant") or "")
    return " ".join(parte for parte in (
        str(hu.get("titulo") or ""), str(hu.get("requerimiento") or ""), f"Quiero {quiero}" if quiero else "",
    ) if parte).strip()[:2000]


def buscar_hu_parecida(
    requerimiento: str,
    lista_hu: Sequence[Mapping[str, Any]],
    *,
    excluir: Iterable[str] = (),
    vectorizador: Vectorizador | None = None,
    minimo: float | None = None,
) -> dict[str, Any] | None:
    """La HU aprobada más parecida si supera el umbral; ``None`` si ninguna se parece o no se pudo medir."""
    texto = (requerimiento or "").strip()
    excluido = {str(item) for item in excluir if item}
    candidata = [hu for hu in lista_hu if str(hu.get("id") or "") not in excluido and texto_hu(hu)]
    if not texto or not candidata:
        return None
    puntaje = similitud_por_referencia(texto[:4000], [texto_hu(hu) for hu in candidata], vectorizador=vectorizador)
    if not puntaje:
        return None
    indice = max(range(len(puntaje)), key=puntaje.__getitem__)
    mejor = puntaje[indice]
    limite = umbral() if minimo is None else minimo
    logger.info("hu_parecida_medida", extra={
        "event": "hu_parecida_medida", "similitud": round(mejor, 3), "umbral": limite, "comparadas": len(candidata),
    })
    if mejor < limite:
        return None
    hu = candidata[indice]
    return {
        "id": str(hu["id"])[:60],
        "codigo": (str(hu.get("codigo") or "").strip()[:60] or None),
        "titulo": str(hu.get("titulo") or "HU aprobada")[:200],
        "similitud": round(min(max(mejor, 0.0), 1.0), 3),
        "estado": hu.get("estado") or "aprobada",
    }


def buscador_desde_repositorio(obtener_repositorio: Callable[[], Any]) -> Callable[[str, Iterable[str]], dict[str, Any] | None]:
    """Buscador del flujo: solo abre el repositorio si hay embeddings configurados (si no, no hay con qué medir)."""

    def buscar(requerimiento: str, excluir: Iterable[str]) -> dict[str, Any] | None:
        from agentes.conocimiento.proveedor import crear_vectorizador
        from agentes.sistemas.contexto import sistema_en_curso

        sistema_id = sistema_en_curso()
        if not sistema_id:
            return None  # sin sistema no hay con qué comparar
        vectorizador = crear_vectorizador()
        if vectorizador is None:
            return None
        repositorio = obtener_repositorio()
        if not hasattr(repositorio, "listar_hu_para_comparar"):
            return None
        try:
            lista_hu = [{**hu, "estado": "aprobada"}
                        for hu in repositorio.listar_hu_para_comparar(MAXIMO_HU_COMPARADA, sistema_id)]
            if hasattr(repositorio, "listar_en_proceso_para_comparar"):
                lista_hu += [{**hu, "estado": "en_proceso"}
                             for hu in repositorio.listar_en_proceso_para_comparar(sistema_id, MAXIMO_HU_COMPARADA)]
        except Exception as exc:  # La base puede fallar; el aviso es opcional y el flujo sigue.
            logger.warning("hu_parecida_sin_repositorio", extra={"event": "hu_parecida_sin_repositorio", "error": type(exc).__name__})
            return None
        return buscar_hu_parecida(requerimiento, lista_hu, excluir=excluir, vectorizador=vectorizador)

    return buscar
