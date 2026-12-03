"""Notificaciones de la persona (pantalla «Notificaciones»): lo que espera su decisión y los avisos sobre sus historias.

- Espera su decisión: sale de los flujos guardados (``espera``) según las acciones de la persona:
  con «Aprobar historia», las historias por aprobar; con «Decidir sobre un cambio», los cambios por decidir; y
  las pausas por baja confianza de un agente, a quien lleva la historia.
- Avisos: su historia fue aprobada, devuelta (con el motivo) o rechazada. Se marcan como leídos (uno o todos)
  y siguen en la lista, con menos énfasis, entre los últimos 30.
- total: lo que espera decisión más los avisos sin leer (el número del menú).
"""
from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Request, status

from agentes.analista.api.sesion import requiere_sesion, usuario_actual
from agentes.seguridad.catalogo import ACCION

router = APIRouter()

_ID = r"^[0-9a-fA-F-]{36}$"
# Qué espera cada flujo → acción que hace falta para decidir y cómo se le llama a la persona.
_POR_DECIDIR = {
    "product_owner_approval": ((ACCION.HISTORIA_APROBAR,), "por_aprobar"),
    "change_decision": ((ACCION.CAMBIO_DECIDIR,), "cambio_por_decidir"),
    # Escalado por baja confianza: le llega a quien lleva la historia (basta una de estas acciones).
    "baja_confianza": ((ACCION.HISTORIA_CREAR, ACCION.HISTORIA_APROBAR, ACCION.CAMBIO_DECIDIR), "baja_confianza"),
    # El requerimiento no corresponde al sistema: lo cierra (o lo confirma) el Product Owner.
    "fuera_de_alcance": ((ACCION.HISTORIA_RECHAZAR,), "fuera_de_alcance"),
}


def _repositorio(request: Request):
    return getattr(request.app.state, "repositorio", None)


@router.get("/pendientes", dependencies=[requiere_sesion])
def listar_pendiente(request: Request, usuario: Annotated[dict[str, Any], Depends(usuario_actual)]) -> dict[str, Any]:
    runtime = getattr(request.app.state, "workflow_runtime", None)
    lista_flujo = runtime.listar() if runtime is not None else []
    por_decidir = []
    for flujo in lista_flujo:
        regla = _POR_DECIDIR.get(flujo.get("espera") or "")
        if regla and any(codigo in usuario["acciones"] for codigo in regla[0]):
            por_decidir.append({
                "tipo": regla[1], "workflow_id": flujo["id"], "titulo": flujo.get("titulo") or "Sin título",
                "modo": flujo.get("modo"), "etapa": flujo.get("etapa"), "historia_id": flujo.get("historia_id"),
                "creado_por": flujo.get("creado_por"),
                "actualizado_en": flujo.get("actualizado_en"),
            })
    repositorio = _repositorio(request)
    avisos = repositorio.listar_aviso(usuario["id"]) if repositorio is not None else []
    sin_leer = sum(1 for item in avisos if not item.get("leido"))
    return {"por_decidir": por_decidir, "avisos": avisos, "total": len(por_decidir) + sin_leer}


@router.post("/pendientes/avisos/{aviso_id}/leido", status_code=status.HTTP_204_NO_CONTENT,
             dependencies=[requiere_sesion])
def marcar_leido(
    aviso_id: Annotated[str, Path(pattern=_ID)], request: Request,
    usuario: Annotated[dict[str, Any], Depends(usuario_actual)],
) -> None:
    repositorio = _repositorio(request)
    if repositorio is not None:
        repositorio.marcar_aviso_leido(aviso_id, usuario["id"])


@router.post("/pendientes/avisos/leidos", status_code=status.HTTP_204_NO_CONTENT, dependencies=[requiere_sesion])
def marcar_todo_leido(request: Request, usuario: Annotated[dict[str, Any], Depends(usuario_actual)]) -> None:
    repositorio = _repositorio(request)
    if repositorio is not None:
        repositorio.marcar_todo_aviso_leido(usuario["id"])
