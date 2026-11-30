"""Lo que decide el servidor al guardar una historia de trabajo, no el navegador.

El navegador manda la historia completa, pero hay campos que no le corresponden:

- **Autor y fechas.** «Creada por» y «creada el» son los de la primera versión guardada; «modificada por» es
  la persona de la sesión y «modificada el», el día en que el servidor la guarda. ``createdById`` guarda el
  usuario que la creó: con él se aplica la separación de funciones (quien crea no aprueba).
- **Estado «aprobada».** Solo la aprobación del Product Owner deja una HU aprobada, y esa aprobación queda en
  el Repositorio de HU. Si la HU no está ahí, el navegador no puede marcarla como aprobada; si está, sigue
  aprobada aunque el navegador mande otro estado. «Firmada» no se guarda: sale de sus documentos.
- **Fecha de aprobación** y la marca de sincronía con el Repositorio: salen del Repositorio de HU.

Las historias que ya estaban aprobadas antes de esta regla, sin estar en el Repositorio, conservan su estado.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

ESTADO_APROBADA = "aprobada"
# Los estados que la persona puede elegir al editar una HU que no está aprobada.
ESTADO_EDITABLE = frozenset({"borrador", "en_analisis", "pendiente_de_informacion", "generada", "revisada"})
ESTADO_INICIAL = "borrador"
SIN_IDENTIFICAR = "Sin identificar"


class EstadoNoPermitidoError(PermissionError):
    """El navegador intentó dejar aprobada una HU que el Product Owner no aprobó."""


def hoy() -> str:
    return datetime.now(UTC).date().isoformat()


def campos_del_servidor(
    datos: dict[str, Any],
    *,
    previa: dict[str, Any] | None,
    nombre: str,
    aprobada_en: str | None,
    fecha: str | None = None,
    usuario_id: str | None = None,
) -> dict[str, Any]:
    """La historia que se guarda: la del navegador con el autor, las fechas y el estado que fija el servidor.

    ``nombre``: la persona de la sesión. ``aprobada_en``: cuándo la aprobó el PO según el Repositorio de HU
    (None si nunca se aprobó).
    """
    fecha = fecha or hoy()
    nombre = (nombre or "").strip()[:60] or SIN_IDENTIFICAR
    resultado = dict(datos)
    resultado.pop("createdById", None)
    if previa:
        resultado["createdBy"] = previa.get("createdBy") or nombre
        resultado["createdAt"] = previa.get("createdAt") or fecha
        if previa.get("createdById"):
            resultado["createdById"] = previa["createdById"]
    else:
        resultado["createdBy"] = nombre
        resultado["createdAt"] = fecha
        if usuario_id:
            resultado["createdById"] = usuario_id
    resultado["updatedBy"] = nombre
    resultado["updatedAt"] = fecha

    estado_previo = (previa or {}).get("status")
    estado = datos.get("status")
    if aprobada_en:
        # Aprobada por el PO: el estado y la fecha de aprobación no los cambia el navegador.
        resultado["status"] = ESTADO_APROBADA
        resultado["approvedAt"] = (previa or {}).get("approvedAt") or datos.get("approvedAt") or aprobada_en
        resultado["repositorySynced"] = True
    elif estado == ESTADO_APROBADA:
        if estado_previo != ESTADO_APROBADA:
            raise EstadoNoPermitidoError(
                "Solo la aprobación del Product Owner deja una HU aprobada. Apruébela desde el asistente.")
        # Aprobada antes de esta regla, sin estar en el Repositorio: conserva lo que tenía.
        if (previa or {}).get("approvedAt"):
            resultado["approvedAt"] = previa["approvedAt"]
        else:
            resultado.pop("approvedAt", None)
        resultado["repositorySynced"] = bool((previa or {}).get("repositorySynced"))
    else:
        resultado["status"] = estado if estado in ESTADO_EDITABLE else (
            estado_previo if estado_previo in ESTADO_EDITABLE else ESTADO_INICIAL)
        resultado.pop("approvedAt", None)
        resultado["repositorySynced"] = False
    return resultado
