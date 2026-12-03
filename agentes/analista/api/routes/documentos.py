"""Documentos de una HU: la historia firmada, sus adendas y otros documentos (ver agentes/documentos/documento_service.py).

- Ver la lista y descargar: quien puede ver historias.
- Adjuntar: la acción «Adjuntar documentos a una HU»; eliminar: «Eliminar documentos de una HU».
El archivo pasa siempre por aquí: el navegador nunca habla con el almacenamiento.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Path, Request, Response, UploadFile, status

from agentes.analista.api.sesion import requiere_accion, usuario_actual
from agentes.documentos.documento_service import (
    CODIGO_ALMACENAMIENTO_NO_CONFIGURADO, CODIGO_DOCUMENTO_GRANDE, DocumentoError, DocumentoService,
)
from agentes.documentos.repositorio_documento import TIPO_FIRMADA, TIPO_OTRO
from agentes.documentos.validacion import tamano_maximo_bytes
from agentes.seguridad.catalogo import ACCION

router = APIRouter()

_ID = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
_Id = Annotated[str, Path(pattern=_ID)]


def servicio_documento(request: Request) -> DocumentoService | None:
    return getattr(request.app.state, "documentos", None)


def _servicio(request: Request) -> DocumentoService:
    servicio = servicio_documento(request)
    if servicio is None:
        raise DocumentoError(CODIGO_ALMACENAMIENTO_NO_CONFIGURADO, "Los documentos no están disponibles.")
    return servicio


@router.get("/historias/{historia_id}/documentos", dependencies=[requiere_accion(ACCION.HISTORIA_VER)])
def listar(historia_id: _Id, request: Request) -> dict[str, Any]:
    return _servicio(request).listar(historia_id)


@router.post("/historias/{historia_id}/documentos", status_code=status.HTTP_201_CREATED,
             dependencies=[requiere_accion(ACCION.HISTORIA_DOCUMENTO_ADJUNTAR)])
async def subir(
    historia_id: _Id,
    request: Request,
    usuario: Annotated[dict[str, Any], Depends(usuario_actual)],
    archivo: Annotated[UploadFile, File()],
    tipo: Annotated[Literal["firmada", "adenda", "otro"], Form()],
    motivo: Annotated[str, Form(max_length=2000)] = "",
    leccion: Annotated[str, Form(max_length=500)] = "",
    categoria: Annotated[str, Form(max_length=60)] = "",
    descripcion: Annotated[str, Form(max_length=300)] = "",
) -> dict[str, Any]:
    servicio = _servicio(request)
    maximo = tamano_maximo_bytes()
    # Se lee un byte de más: así se sabe si pasó del máximo sin cargar en memoria un archivo enorme.
    contenido = await archivo.read(maximo + 1)
    if len(contenido) > maximo:
        raise DocumentoError(CODIGO_DOCUMENTO_GRANDE,
                             f"El archivo pesa más de {maximo // (1024 * 1024)} MB. Redúzcalo e inténtelo de nuevo.")
    nombre = archivo.filename or "documento"
    if tipo == TIPO_FIRMADA:
        return servicio.subir_firmada(historia_id, nombre=nombre, contenido=contenido, usuario=usuario)
    if tipo == TIPO_OTRO:
        return servicio.subir_otro(historia_id, nombre=nombre, contenido=contenido, usuario=usuario, descripcion=descripcion)
    return servicio.subir_adenda(historia_id, nombre=nombre, contenido=contenido, usuario=usuario,
                                 motivo=motivo, leccion=leccion, categoria=categoria)


@router.get("/historias/{historia_id}/documentos/{documento_id}/archivo",
            dependencies=[requiere_accion(ACCION.HISTORIA_VER)])
def descargar(historia_id: _Id, documento_id: _Id, request: Request) -> Response:
    documento, contenido = _servicio(request).descargar(historia_id, documento_id)
    nombre = documento["nombre"]
    simple = "".join(caracter if caracter.isascii() and caracter not in '"\\;' else "_" for caracter in nombre)
    return Response(content=contenido, media_type=documento["tipo_contenido"], headers={
        "Content-Disposition": f"attachment; filename=\"{simple}\"; filename*=UTF-8''{quote(nombre)}",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    })


@router.delete("/historias/{historia_id}/documentos/{documento_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[requiere_accion(ACCION.HISTORIA_DOCUMENTO_ELIMINAR)])
def eliminar(historia_id: _Id, documento_id: _Id, request: Request,
             usuario: Annotated[dict[str, Any], Depends(usuario_actual)]) -> Response:
    _servicio(request).eliminar(historia_id, documento_id, usuario=usuario)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

