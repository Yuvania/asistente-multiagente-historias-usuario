"""Sistemas que reciben historias de usuario y sus fuentes (ver agentes/sistemas/sistema_service.py).

- Ver la lista y las fuentes: «Acceder a Sistemas y sus fuentes».
- Registrar un sistema y volver a leer su código: «Registrar sistemas y revisar su código».
- Aprobar, editar o descartar fuentes y publicar: «Aprobar, editar o descartar las fuentes de un sistema».
- La lista de sistemas activos (para el selector de la HU) la puede leer cualquier sesión.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Path, Request, status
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


class DecisionFuente(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    accion: Literal["aprobar", "descartar", "aceptar_cambio", "mantener", "editar"]
    titulo: str | None = Field(default=None, max_length=200)
    texto: str | None = Field(default=None, max_length=4000)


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


@router.post("/sistemas/{sistema_id}/revisar-codigo", dependencies=[requiere_accion(ACCION.SISTEMA_ADMINISTRAR)])
def revisar_codigo(sistema_id: _Id, request: Request, usuario: _Usuario) -> dict[str, Any]:
    return _servicio(request).revisar_codigo(sistema_id, usuario)


@router.patch("/sistemas/{sistema_id}/fuentes/{fuente_id}",
              dependencies=[requiere_accion(ACCION.SISTEMA_FUENTE_APROBAR)])
def decidir(sistema_id: _Id, fuente_id: _Id, datos: DecisionFuente, request: Request, usuario: _Usuario) -> dict[str, Any]:
    return _servicio(request).decidir(sistema_id, fuente_id, datos.accion, usuario, datos.titulo, datos.texto)


@router.post("/sistemas/{sistema_id}/publicar", dependencies=[requiere_accion(ACCION.SISTEMA_FUENTE_APROBAR)])
def publicar(sistema_id: _Id, request: Request, usuario: _Usuario) -> dict[str, Any]:
    return _servicio(request).publicar(sistema_id, usuario)
