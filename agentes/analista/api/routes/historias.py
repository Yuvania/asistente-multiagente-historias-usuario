"""Historias de trabajo del equipo: se guardan en la base de datos y se comparten entre dispositivos."""
from __future__ import annotations

import json
from typing import Annotated, Any

from fastapi import APIRouter, Body, Path, Query, Request, Response, status

from agentes.analista.api.errors import WorkflowApiError
from agentes.analista.api.sesion import requiere_accion, seguridad_activa, usuario_actual
from agentes.analista.core.models import ErrorCode
from agentes.historias.campos_servidor import EstadoNoPermitidoError, campos_del_servidor
from agentes.documentos.repositorio_documento import RESUMEN_VACIO
from agentes.historias.paginacion import CANTIDAD_PREDETERMINADA, FiltroHistoria, paginar_historia
from agentes.seguridad.catalogo import ACCION
from agentes.analista.memory.repositorio import RepositorioError, RepositorioHU
from agentes.analista.api.routes.documentos import servicio_documento
from agentes.documentos.documento_service import CAMPO_RESUMEN

router = APIRouter()

_ID = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
_MAX_BYTES = 200_000


def _repo(request: Request) -> RepositorioHU:
    return request.app.state.repositorio


MENSAJE_ELIMINAR_FIRMADA = ("Una HU firmada no se elimina: es el registro de lo que se acordó. Si de verdad debe "
                            "quitarse, elimine primero su documento firmado.")


def _exigir_no_firmada_para_eliminar(request: Request, historia_id: str) -> None:
    servicio = servicio_documento(request)
    if servicio is not None:
        servicio.exigir_no_firmada(historia_id, MENSAJE_ELIMINAR_FIRMADA)


@router.get("/historias", dependencies=[requiere_accion(ACCION.HISTORIA_VER)])
def listar(request: Request) -> list[dict[str, Any]]:
    lista = _repo(request).listar_historias()
    servicio = servicio_documento(request)
    if servicio is None:
        return lista
    # Cada historia lleva si está firmada y cuántas adendas y otros documentos tiene (lo calcula el servidor; no se guarda).
    resumen = servicio.resumen_todas()
    return [{**item, CAMPO_RESUMEN: resumen.get(str(item.get("id")), dict(RESUMEN_VACIO))} for item in lista]


@router.get("/historias/pagina", dependencies=[requiere_accion(ACCION.HISTORIA_VER)])
def listar_pagina(
    request: Request,
    pagina: Annotated[int, Query(ge=1, le=100_000)] = 1,
    cantidad: Annotated[int, Query(ge=1, le=100)] = CANTIDAD_PREDETERMINADA,
    codigo: Annotated[str, Query(max_length=60)] = "",
    titulo: Annotated[str, Query(max_length=200)] = "",
    estado: Annotated[str, Query(max_length=40)] = "",
    sistema: Annotated[str, Query(max_length=120)] = "",
    anio: Annotated[int | None, Query(ge=2000, le=2100)] = None,
    documento: Annotated[str, Query(max_length=20)] = "",
) -> dict[str, Any]:
    """Una página de historias con filtros: solo el resumen de cada fila y los datos del paginador."""
    servicio = servicio_documento(request)
    resumen = servicio.resumen_todas() if servicio is not None else {}
    return paginar_historia(
        _repo(request).listar_historias(),
        filtro=FiltroHistoria(codigo=codigo.strip(), titulo=titulo.strip(), estado=estado.strip(),
                              sistema=sistema.strip(), anio=anio, documento=documento.strip()),
        pagina=pagina, cantidad=cantidad, resumen_documento=resumen, campo_documento=CAMPO_RESUMEN,
    )


# La historia de trabajo se guarda en cada paso: al crearla, responder, editarla o decidir sobre ella.
@router.put("/historias/{historia_id}", dependencies=[requiere_accion(
    ACCION.HISTORIA_CREAR, ACCION.HISTORIA_EDITAR, ACCION.HISTORIA_RESPONDER_NEGOCIO,
    ACCION.HISTORIA_APROBAR, ACCION.HISTORIA_DEVOLVER, ACCION.HISTORIA_RECHAZAR,
)])
def guardar(
    historia_id: Annotated[str, Path(pattern=_ID)],
    request: Request,
    datos: Annotated[dict[str, Any], Body()],
) -> dict[str, Any]:
    if str(datos.get("id", "")) != historia_id:
        raise RepositorioError("El identificador de la historia no coincide con la ruta.")
    if len(json.dumps(datos, ensure_ascii=False).encode("utf-8")) > _MAX_BYTES:
        raise RepositorioError("La historia es demasiado grande para guardarse.")
    datos = {clave: valor for clave, valor in datos.items() if clave != CAMPO_RESUMEN}
    repositorio = _repo(request)
    # El autor, las fechas y el estado «aprobada» los decide el servidor (ver campos_servidor.py).
    usuario = usuario_actual(request)
    # Sin seguridad (desarrollo local y CI) no hay persona de sesión: se usa el nombre que escribió.
    nombre = usuario.get("nombre") if seguridad_activa(request) else (usuario.get("nombre") or datos.get("updatedBy"))
    try:
        datos = campos_del_servidor(datos, previa=repositorio.obtener_historia(historia_id), nombre=nombre or "",
                                    aprobada_en=repositorio.aprobada_en(historia_id),
                                    usuario_id=usuario.get("id") if seguridad_activa(request) else None)
    except EstadoNoPermitidoError as error:
        raise WorkflowApiError(ErrorCode.PERMISO_DENEGADO, str(error), status_code=403) from error
    servicio = servicio_documento(request)
    if servicio is not None:
        # Una HU firmada no admite revisiones ni ediciones: solo cambia su bitácora.
        servicio.exigir_contenido_sin_cambio(historia_id, datos)
    return repositorio.guardar_historia(historia_id, datos)


@router.delete("/historias/{historia_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[requiere_accion(ACCION.HISTORIA_ELIMINAR)])
def eliminar(historia_id: Annotated[str, Path(pattern=_ID)], request: Request) -> Response:
    _exigir_no_firmada_para_eliminar(request, historia_id)
    _repo(request).eliminar_historia(historia_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
