"""Repositorio de HU y lecciones aprendidas: la memoria de largo plazo del agente."""
from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from agentes.analista.api.sesion import (
    exigir_accion, exigir_separacion_de_funciones, requiere_accion, seguridad_activa, usuario_actual,
)
from agentes.seguridad.catalogo import ACCION
from agentes.analista.memory.repositorio import RepositorioError, RepositorioHU, detect_personal_data
from agentes.analista.api.routes.documentos import servicio_documento
from agentes.analista.api.routes.historias import _exigir_no_firmada_para_eliminar

router = APIRouter()

# Todos los identificadores son GUID.
_GUID = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"

_Categoria = Literal[
    "Reglas de negocio", "Datos requeridos", "Validaciones", "Excepciones", "Comportamiento esperado",
]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class HistoriaIn(_Model):
    asA: str = Field(min_length=1, max_length=500)
    iWant: str = Field(min_length=1, max_length=500)
    soThat: str = Field(min_length=1, max_length=500)


class CriterioIn(_Model):
    text: str = Field(min_length=1, max_length=500)
    given: str = Field(default="", max_length=500)
    when: str = Field(default="", max_length=500)
    then: str = Field(default="", max_length=500)


class AclaracionIn(_Model):
    pregunta: str = Field(min_length=1, max_length=500)
    respuesta: str = Field(min_length=1, max_length=1000)


class HuIn(_Model):
    id: str = Field(pattern=_GUID)
    codigo: str = Field(default="", max_length=60)
    titulo: str = Field(min_length=1, max_length=200)
    tipo_informacion: str = Field(min_length=1, max_length=60)
    requerimiento: str = Field(min_length=1, max_length=4000)
    historia: HistoriaIn
    criterios: list[CriterioIn] = Field(max_length=20)
    aclaraciones: list[AclaracionIn] = Field(max_length=10)
    # El Product Owner confirma que la HU no contiene datos personales reales.
    confirmo_anonimizada: Literal[True]


class HuOut(_Model):
    id: str
    titulo: str
    aprobada_en: str


class CambioIn(_Model):
    hu_id: str = Field(pattern=_GUID)
    solicitud: str = Field(min_length=1, max_length=2000)
    clasificacion: Literal["aclaracion", "correccion", "cambio_alcance"]
    causa_raiz: _Categoria | None = None
    pregunta_sugerida: str | None = Field(default=None, min_length=1, max_length=500)
    terminos: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default_factory=list, max_length=10)


class CambioOut(_Model):
    solicitud_id: str
    leccion_id: str | None = None
    estado: Literal["propuesta"] | None = None


class DecisionIn(_Model):
    decision: Literal["aprobar", "rechazar"]


def _repo(request: Request) -> RepositorioHU:
    return request.app.state.repositorio


def _exigir_no_firmada(request: Request, hu_id: str) -> None:
    """Una HU firmada no admite revisiones ni cambios (solo una HU nueva o una adenda)."""
    servicio = servicio_documento(request)
    if servicio is not None:
        servicio.exigir_no_firmada(hu_id)


def _reject_personal_data(*texts: str) -> None:
    findings = detect_personal_data(*texts)
    if findings:
        raise RepositorioError(
            "El texto parece contener datos personales (" + ", ".join(findings) + "). Anonimícelo antes de guardarlo."
        )


@router.post("/repositorio/historias", response_model=HuOut, status_code=status.HTTP_201_CREATED,
             dependencies=[requiere_accion(ACCION.HISTORIA_APROBAR, ACCION.HISTORIA_EDITAR)])
def guardar_historia(payload: HuIn, request: Request) -> dict:
    texts = [
        payload.titulo, payload.requerimiento, payload.historia.asA, payload.historia.iWant, payload.historia.soThat,
        *[c.text for c in payload.criterios], *[a.pregunta for a in payload.aclaraciones],
        *[a.respuesta for a in payload.aclaraciones],
    ]
    _reject_personal_data(*texts)
    _exigir_no_firmada(request, payload.id)
    repositorio = _repo(request)
    if repositorio.aprobada_en(payload.id) is None:
        # Entrar al Repositorio de HU es aprobarla: hace falta la acción de aprobar (editar solo actualiza una HU
        # que ya está) y quien creó la historia no la aprueba (separación de funciones).
        usuario = usuario_actual(request)
        exigir_accion(usuario, ACCION.HISTORIA_APROBAR)
        if seguridad_activa(request):
            exigir_separacion_de_funciones((repositorio.obtener_historia(payload.id) or {}).get("createdById"), usuario)
    data = payload.model_dump(exclude={"confirmo_anonimizada"})
    return repositorio.guardar_hu(data)


@router.get("/repositorio/historias", response_model=list[HuOut], dependencies=[requiere_accion(ACCION.HISTORIA_VER)])
def listar_historias(request: Request) -> list[dict]:
    return _repo(request).listar_hu()


@router.delete("/repositorio/historias/{hu_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[requiere_accion(ACCION.HISTORIA_ELIMINAR)])
def eliminar_historia(hu_id: Annotated[str, Path(pattern=_GUID)], request: Request) -> Response:
    _exigir_no_firmada_para_eliminar(request, hu_id)
    _repo(request).eliminar_hu(hu_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/repositorio/cambios", response_model=CambioOut, status_code=status.HTTP_201_CREATED,
             dependencies=[requiere_accion(ACCION.CAMBIO_SOLICITAR)])
def registrar_cambio(payload: CambioIn, request: Request) -> dict:
    _reject_personal_data(payload.solicitud, payload.pregunta_sugerida or "", *payload.terminos)
    _exigir_no_firmada(request, payload.hu_id)
    return _repo(request).registrar_cambio(**payload.model_dump())


@router.get("/repositorio/cambios", dependencies=[requiere_accion(ACCION.HISTORIA_VER)])
def listar_cambios(request: Request, hu_id: Annotated[str | None, Query(pattern=_GUID)] = None) -> list[dict]:
    return _repo(request).listar_cambios(hu_id)


@router.get("/repositorio/lecciones", dependencies=[requiere_accion(ACCION.LECCION_VER)])
def listar_lecciones(
    request: Request,
    estado: Annotated[Literal["propuesta", "aprobada", "rechazada"] | None, Query()] = None,
) -> list[dict]:
    return _repo(request).listar_lecciones(estado)


@router.post("/repositorio/lecciones/{leccion_id}/decision", dependencies=[requiere_accion(ACCION.LECCION_DECIDIR)])
def decidir_leccion(leccion_id: Annotated[str, Path(pattern=_GUID)], payload: DecisionIn, request: Request) -> dict:
    return _repo(request).decidir_leccion(leccion_id, payload.decision)
