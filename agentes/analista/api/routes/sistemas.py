"""Sistemas que reciben historias de usuario y sus fuentes (ver agentes/sistemas/sistema_service.py).

- Ver la lista y las fuentes: «Acceder a Sistemas y sus fuentes».
- Crear, editar o eliminar un sistema: «Crear, editar o eliminar sistemas». Uno con HU no se elimina ni cambia de
  nombre: primero se eliminan sus historias de usuario.
- Agregar, editar o eliminar fuentes (glosario, reglas y módulos): «Agregar, editar o eliminar las fuentes de un
  sistema». No hay nada que aprobar: lo generado desde el código queda vigente.
- La lista de sistemas activos (para el selector de la HU) la puede leer cualquier sesión.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Path, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from agentes.analista.api.sesion import requiere_accion, requiere_sesion, usuario_actual
from agentes.seguridad.catalogo import ACCION
from agentes.sistemas.sistema_service import SistemaError, SistemaService

router = APIRouter()

_ID = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
_Id = Annotated[str, Path(pattern=_ID)]
_Usuario = Annotated[dict[str, Any], Depends(usuario_actual)]


class SistemaNuevo(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    nombre: str = Field(min_length=2, max_length=120)
    descripcion: str = Field(default="", max_length=500)
    repositorio_url: str = Field(min_length=8, max_length=300)
    rama: str = Field(default="main", max_length=100)


class SistemaCambio(SistemaNuevo):
    pass


class FuenteDatos(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    titulo: str = Field(min_length=2, max_length=200)
    texto: str = Field(min_length=3, max_length=4000)


class FuenteNueva(FuenteDatos):
    tipo: Literal["glosario", "regla", "modulo"]


def _servicio(request: Request) -> SistemaService:
    servicio = getattr(request.app.state, "sistemas", None)
    if servicio is None:
        raise SistemaError("Los sistemas no están disponibles.")
    return servicio


@router.get("/sistemas", dependencies=[requiere_accion(ACCION.SISTEMA_VER)])
def listar(request: Request) -> dict[str, Any]:
    return {"sistemas": _servicio(request).listar()}


@router.get("/sistemas/activos", dependencies=[requiere_sesion])
def listar_activo(request: Request) -> dict[str, Any]:
    return {"sistemas": _servicio(request).listar_activo()}


@router.post("/sistemas", status_code=status.HTTP_201_CREATED,
             dependencies=[requiere_accion(ACCION.SISTEMA_ADMINISTRAR)])
def registrar(datos: SistemaNuevo, request: Request, usuario: _Usuario) -> dict[str, Any]:
    return _servicio(request).registrar(datos.model_dump(), usuario)


@router.get("/sistemas/{sistema_id}", dependencies=[requiere_accion(ACCION.SISTEMA_VER)])
def obtener(sistema_id: _Id, request: Request) -> dict[str, Any]:
    return _servicio(request).obtener(sistema_id)


@router.put("/sistemas/{sistema_id}", dependencies=[requiere_accion(ACCION.SISTEMA_ADMINISTRAR)])
def actualizar(sistema_id: _Id, datos: SistemaCambio, request: Request, usuario: _Usuario) -> dict[str, Any]:
    return _servicio(request).actualizar(sistema_id, datos.model_dump(), usuario)


@router.delete("/sistemas/{sistema_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[requiere_accion(ACCION.SISTEMA_ADMINISTRAR)])
def eliminar(sistema_id: _Id, request: Request, usuario: _Usuario) -> Response:
    _servicio(request).eliminar(sistema_id, usuario)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/sistemas/{sistema_id}/fuentes", status_code=status.HTTP_201_CREATED,
             dependencies=[requiere_accion(ACCION.SISTEMA_FUENTE_APROBAR)])
def crear_fuente(sistema_id: _Id, datos: FuenteNueva, request: Request, usuario: _Usuario) -> dict[str, Any]:
    return _servicio(request).crear_fuente(sistema_id, datos.tipo, datos.titulo, datos.texto, usuario)


@router.put("/sistemas/{sistema_id}/fuentes/{fuente_id}", dependencies=[requiere_accion(ACCION.SISTEMA_FUENTE_APROBAR)])
def editar_fuente(sistema_id: _Id, fuente_id: _Id, datos: FuenteDatos, request: Request, usuario: _Usuario) -> dict[str, Any]:
    return _servicio(request).editar_fuente(sistema_id, fuente_id, datos.titulo, datos.texto, usuario)


@router.delete("/sistemas/{sistema_id}/fuentes/{fuente_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[requiere_accion(ACCION.SISTEMA_FUENTE_APROBAR)])
def eliminar_fuente(sistema_id: _Id, fuente_id: _Id, request: Request, usuario: _Usuario) -> Response:
    _servicio(request).eliminar_fuente(sistema_id, fuente_id, usuario)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
