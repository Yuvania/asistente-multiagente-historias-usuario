"""Inicio de sesión y Mantenimiento: usuarios con sus roles y roles con sus acciones."""
from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from agentes.analista.api.errors import WorkflowApiError
from agentes.analista.api.sesion import (
    COOKIE_SESION, requiere_accion, requiere_sesion, ruta_publica, seguridad_activa, usuario_actual,
    usuario_de_solicitud,
)
from agentes.analista.core.models import ErrorCode
from agentes.seguridad.catalogo import ACCION, LISTA_ACCION
from agentes.seguridad.entra_service import AUTENTICACION_ENTRA, AUTENTICACION_LOCAL, EntraError, EntraService

COOKIE_FLUJO = "historias_flujo"
_RUTA_COOKIE_FLUJO = "/api/analista/sesion"
_DURACION_COOKIE_SESION = 12 * 60 * 60

router = APIRouter()


class InicioSesion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    usuario: str = Field(min_length=1, max_length=60)
    clave: str = Field(min_length=1, max_length=200)


class UsuarioNuevo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    usuario: str = Field(min_length=3, max_length=60)
    nombre: str = Field(min_length=1, max_length=120)
    clave: str = Field(min_length=8, max_length=200)
    roles: list[str] = Field(default_factory=list, max_length=50)


class UsuarioCambio(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str | None = Field(default=None, max_length=120)
    activo: bool | None = None
    clave: str | None = Field(default=None, max_length=200)
    roles: list[str] | None = Field(default=None, max_length=50)


class RolDatos(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str | None = Field(default=None, max_length=80)
    descripcion: str | None = Field(default=None, max_length=300)
    acciones: list[str] | None = Field(default=None, max_length=200)
    activo: bool | None = None


def _seguridad(request: Request):
    repositorio = getattr(request.app.state, "seguridad", None)
    if repositorio is None:
        raise WorkflowApiError(
            ErrorCode.DEPENDENCY_UNAVAILABLE,
            "La seguridad no está activa en este ambiente (falta AUTENTICACION=entra, o ACCESO_USUARIO y ACCESO_CLAVE).",
            status_code=503,
        )
    return repositorio


def autenticacion(request: Request) -> str:
    """«entra» (Microsoft) o «local» (usuario y contraseña de la aplicación)."""
    return getattr(request.app.state, "autenticacion", AUTENTICACION_LOCAL)


def _entra(request: Request) -> EntraService:
    servicio = getattr(request.app.state, "entra", None)
    if servicio is None or autenticacion(request) != AUTENTICACION_ENTRA:
        raise WorkflowApiError(ErrorCode.INVALID_INPUT, "El inicio de sesión con Microsoft no está activo.",
                               status_code=400)
    return servicio


def _exigir_local(request: Request) -> None:
    if autenticacion(request) == AUTENTICACION_ENTRA:
        raise WorkflowApiError(ErrorCode.INVALID_INPUT,
                               "Las contraseñas las administra Microsoft: aquí solo se asignan los roles.",
                               status_code=400)


def _sesion(request: Request, encontrado: dict[str, Any] | None) -> dict[str, Any]:
    return {"seguridad": seguridad_activa(request), "usuario": encontrado, "autenticacion": autenticacion(request)}


def _url_base(request: Request) -> str:
    return _entra(request).url_base(str(request.base_url))


def _cookie_segura(url_base: str) -> bool:
    return url_base.startswith("https://")


# --- Sesión ----------------------------------------------------------------
@router.get("/sesion", dependencies=[ruta_publica])
def leer_sesion(request: Request) -> dict[str, Any]:
    """Si la seguridad está activa y no hay sesión, ``usuario`` es null y la interfaz pide iniciar sesión."""
    return _sesion(request, usuario_de_solicitud(request))


@router.post("/sesion", dependencies=[ruta_publica])
def iniciar_sesion(body: InicioSesion, request: Request) -> dict[str, Any]:
    if autenticacion(request) == AUTENTICACION_ENTRA:
        raise WorkflowApiError(ErrorCode.INVALID_INPUT, "Inicie sesión con su cuenta de Microsoft.", status_code=400)
    seguridad = _seguridad(request)
    encontrado = seguridad.autenticar(body.usuario, body.clave)
    if encontrado is None:
        raise WorkflowApiError(ErrorCode.SESION_REQUERIDA, "Usuario o contraseña incorrectos.", status_code=401)
    token = request.app.state.firma_sesion.emitir(encontrado["id"], version=seguridad.version_sesion(encontrado["id"]) or 0)
    return {**_sesion(request, encontrado), "token": token}


@router.get("/sesion/entrar", dependencies=[ruta_publica])
def entrar_con_microsoft(request: Request) -> RedirectResponse:
    """Lleva a la persona a Microsoft. El estado queda en una cookie para comprobar el regreso."""
    url_base = _url_base(request)
    try:
        direccion, estado = _entra(request).iniciar(url_base)
    except EntraError as error:
        return RedirectResponse(f"{url_base}/?error_sesion={error.codigo}", status_code=status.HTTP_302_FOUND)
    respuesta = RedirectResponse(direccion, status_code=status.HTTP_302_FOUND)
    respuesta.set_cookie(COOKIE_FLUJO, estado, max_age=600, httponly=True, secure=_cookie_segura(url_base),
                         samesite="lax", path=_RUTA_COOKIE_FLUJO)
    return respuesta


@router.get("/sesion/callback", dependencies=[ruta_publica])
def regreso_de_microsoft(request: Request) -> RedirectResponse:
    """Microsoft devuelve a la persona aquí, al entrar y también al cerrar sesión (sin código)."""
    servicio = _entra(request)
    url_base = _url_base(request)
    parametros = dict(request.query_params)
    if not parametros.get("code") and not parametros.get("error"):
        return RedirectResponse(f"{url_base}/", status_code=status.HTTP_302_FOUND)
    destino = f"{url_base}/"
    token = ""
    try:
        persona = servicio.completar(parametros, request.cookies.get(COOKIE_FLUJO, ""))
        seguridad = _seguridad(request)
        encontrado = seguridad.ingresar_con_entra(
            oid=persona.oid, usuario_entra=persona.usuario, nombre=persona.nombre,
            es_administrador_inicial=servicio.es_administrador_inicial(persona.oid))
        if not encontrado["activo"]:
            raise EntraError("inactivo", "Su usuario está desactivado en la aplicación.")
        token = request.app.state.firma_sesion.emitir(
            encontrado["id"], version=seguridad.version_sesion(encontrado["id"]) or 0)
    except EntraError as error:
        destino = f"{url_base}/?error_sesion={error.codigo}"
    respuesta = RedirectResponse(destino, status_code=status.HTTP_302_FOUND)
    respuesta.delete_cookie(COOKIE_FLUJO, path=_RUTA_COOKIE_FLUJO)
    if token:
        respuesta.set_cookie(COOKIE_SESION, token, max_age=_DURACION_COOKIE_SESION, httponly=True,
                             secure=_cookie_segura(url_base), samesite="lax", path="/")
    return respuesta


@router.post("/sesion/salir", dependencies=[requiere_sesion])
def cerrar_sesion(request: Request, response: Response,
                  actual: Annotated[dict[str, Any], Depends(usuario_actual)]) -> dict[str, Any]:
    """Invalida todas las sesiones de la persona y, con Microsoft, devuelve la dirección para cerrar allá."""
    salida = None
    if seguridad_activa(request):
        _seguridad(request).cerrar_sesiones(actual["id"])
        if autenticacion(request) == AUTENTICACION_ENTRA:
            salida = _entra(request).url_salida(_url_base(request))
    response.delete_cookie(COOKIE_SESION, path="/")
    return {"salida_url": salida}


@router.get("/sesion/aprobadores", dependencies=[requiere_sesion])
def listar_aprobador(request: Request) -> list[dict[str, str]]:
    """Personas que pueden aprobar historias (para indicar a quién le queda pendiente)."""
    if not seguridad_activa(request):
        return []
    return [{"id": u["id"], "nombre": u["nombre"]} for u in request.app.state.seguridad.listar_usuario()
            if u["activo"] and ACCION.HISTORIA_APROBAR in u["acciones"]]


# --- Mantenimiento ---------------------------------------------------------
@router.get("/mantenimiento/acciones", dependencies=[requiere_accion(ACCION.MANTENIMIENTO_VER)])
def listar_accion() -> list[dict[str, str]]:
    return [{"codigo": a.codigo, "nombre": a.nombre, "modulo": a.modulo} for a in LISTA_ACCION]


@router.get("/mantenimiento/usuarios", dependencies=[requiere_accion(ACCION.MANTENIMIENTO_VER)])
def listar_usuario(request: Request, busqueda: Annotated[str, Query(max_length=120)] = "") -> list[dict[str, Any]]:
    return _seguridad(request).listar_usuario(busqueda)


@router.get("/mantenimiento/usuarios/{usuario_id}", dependencies=[requiere_accion(ACCION.MANTENIMIENTO_VER)])
def obtener_usuario(usuario_id: str, request: Request) -> dict[str, Any]:
    encontrado = _seguridad(request).obtener_usuario(usuario_id)
    if encontrado is None:
        raise WorkflowApiError(ErrorCode.REPOSITORY_NOT_FOUND, "No existe ese usuario.", status_code=404)
    return encontrado


@router.post("/mantenimiento/usuarios", status_code=status.HTTP_201_CREATED,
             dependencies=[requiere_accion(ACCION.USUARIO_ADMINISTRAR)])
def crear_usuario(body: UsuarioNuevo, request: Request,
                  actual: Annotated[dict[str, Any], Depends(usuario_actual)]) -> dict[str, Any]:
    _exigir_local(request)
    return _seguridad(request).crear_usuario(body.usuario, body.nombre, body.clave, body.roles, autor=actual)


@router.put("/mantenimiento/usuarios/{usuario_id}", dependencies=[requiere_accion(ACCION.USUARIO_ADMINISTRAR)])
def actualizar_usuario(
    usuario_id: str, body: UsuarioCambio, request: Request,
    actual: Annotated[dict[str, Any], Depends(usuario_actual)],
) -> dict[str, Any]:
    if usuario_id == actual["id"] and body.activo is False:
        raise WorkflowApiError(ErrorCode.INVALID_INPUT, "No puede desactivar su propio usuario.", status_code=400)
    if body.clave:
        _exigir_local(request)
    return _seguridad(request).actualizar_usuario(
        usuario_id, nombre=body.nombre, activo=body.activo, clave=body.clave, lista_rol_id=body.roles, autor=actual)


@router.get("/mantenimiento/roles", dependencies=[requiere_accion(ACCION.MANTENIMIENTO_VER)])
def listar_rol(request: Request) -> list[dict[str, Any]]:
    return _seguridad(request).listar_rol()


@router.post("/mantenimiento/roles", status_code=status.HTTP_201_CREATED,
             dependencies=[requiere_accion(ACCION.ROL_ADMINISTRAR)])
def crear_rol(body: RolDatos, request: Request,
              actual: Annotated[dict[str, Any], Depends(usuario_actual)]) -> dict[str, Any]:
    return _seguridad(request).crear_rol(body.nombre or "", body.descripcion or "", body.acciones or [], autor=actual)


@router.put("/mantenimiento/roles/{rol_id}", dependencies=[requiere_accion(ACCION.ROL_ADMINISTRAR)])
def actualizar_rol(rol_id: str, body: RolDatos, request: Request,
                   actual: Annotated[dict[str, Any], Depends(usuario_actual)]) -> dict[str, Any]:
    return _seguridad(request).actualizar_rol(
        rol_id, nombre=body.nombre, descripcion=body.descripcion, lista_accion=body.acciones, activo=body.activo,
        autor=actual)


@router.delete("/mantenimiento/roles/{rol_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[requiere_accion(ACCION.ROL_ADMINISTRAR)])
def eliminar_rol(rol_id: str, request: Request, actual: Annotated[dict[str, Any], Depends(usuario_actual)]) -> None:
    _seguridad(request).eliminar_rol(rol_id, autor=actual)

