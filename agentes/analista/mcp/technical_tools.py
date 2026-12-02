"""Servidor MCP del Asesor Técnico: el código del sistema de la HU, sus reglas, HU similares y estándares.

El código es el del repositorio registrado para el sistema de la HU (``agentes/sistemas/codigo_sistema.py``):
no hay un repositorio fijo. El sistema lo agrega la sesión MCP (``sistema_id``), no el agente. Las herramientas
solo leen texto de archivos de código y documentación dentro de esa copia: nunca importan, ejecutan ni escriben.
"""
from __future__ import annotations

from typing import Any, Literal

from fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, Field, field_validator

from agentes.analista.core.agent_registry import AgentId
from agentes.analista.mcp.tools import (
    KnowledgeCitation,
    StandardEntry,
    StandardsResult,
    ToolModel,
    crear_servidor,
    servidor_del_agente,
)
from agentes.sistemas import codigo_sistema

MAXIMO_CONTENIDO = 12_000

__all__ = [
    "CodeFileResult", "CodeSearchRequest", "CodeSearchResult", "CodeSource", "KnowledgeCitation",
    "ReferenceSearchResult", "StandardEntry", "StandardsResult", "buscar_referencias_codigo",
    "consultar_codigo_demo", "leer_archivo_codigo", "technical_mcp",
]

_SIN_CODIGO = ("El código de este sistema no está disponible (no se pudo descargar su repositorio o la HU no "
               "tiene sistema). Trabaja con las reglas del sistema y anótalo como pendiente técnico.")

MAXIMO_REFERENCIA = 40


class CodeSearchRequest(BaseModel):
    """Request contract intentionally has no caller-controlled path field."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    consulta: str = Field(min_length=1, max_length=4000)
    limite: int = Field(default=12, ge=1, le=12)


class CodeSource(ToolModel):
    source_id: str = Field(min_length=1, max_length=160)
    source_ref: str = Field(min_length=1, max_length=300)
    contenido: str = Field(min_length=1, max_length=MAXIMO_CONTENIDO)
    contenido_no_confiable: Literal[True]


class CodeSearchResult(ToolModel):
    fuentes: list[CodeSource] = Field(max_length=12)
    total: int = Field(ge=0, le=12)
    origen: Literal["simulado", "sistema"]
    status: Literal["ok", "degraded"] = "ok"
    backend: Literal["azure", "local", "none"] = "local"
    sources: list[KnowledgeCitation] = Field(default_factory=list, max_length=25)
    repositorio: dict[str, Any] | None = None

    @field_validator("total")
    @classmethod
    def total_matches_items(cls, total: int, info):
        items = info.data.get("fuentes")
        if items is not None and total != len(items):
            raise ValueError("total debe coincidir con las fuentes")
        return total


class CodeReference(ToolModel):
    source_id: str = Field(min_length=1, max_length=160)
    source_ref: str = Field(min_length=1, max_length=300)
    linea: int = Field(ge=1)
    texto: str = Field(min_length=1, max_length=300)
    contenido_no_confiable: Literal[True]


class ReferenceSearchResult(ToolModel):
    termino: str = Field(min_length=2, max_length=80)
    coincidencias: list[CodeReference] = Field(max_length=MAXIMO_REFERENCIA)
    total: int = Field(ge=0)
    archivos: list[str] = Field(max_length=MAXIMO_REFERENCIA)
    recortado: bool = False
    repositorio: dict[str, Any] | None = None
    aviso: str | None = Field(default=None, max_length=300)


class CodeFileResult(ToolModel):
    encontrado: bool
    archivo: CodeSource | None = None
    motivo: str | None = Field(default=None, max_length=300)
    repositorio: dict[str, Any] | None = None


def _recortar_contenido(texto: str, que: str) -> str:
    return texto if len(texto) <= MAXIMO_CONTENIDO else texto[: MAXIMO_CONTENIDO - 40] + f"\n… [{que} recortado]"


def _raiz(sistema_id: str):
    try:
        return codigo_sistema.raiz_sistema(sistema_id)
    except codigo_sistema.CodigoNoDisponibleError:
        return None


def consultar_codigo_demo(consulta: str, limite: int = 12, sistema_id: str = "") -> CodeSearchResult:
    """Búsqueda por palabras en el código del sistema de la HU; el contenido es dato no confiable."""
    request = CodeSearchRequest(consulta=consulta, limite=limite)
    raiz = _raiz(sistema_id)
    if raiz is None:
        return CodeSearchResult(fuentes=[], total=0, origen="sistema", status="degraded", backend="none",
                                repositorio={"tipo": "no_disponible", "aviso": _SIN_CODIGO})
    lista = codigo_sistema.buscar_por_palabra(raiz, request.consulta, request.limite)
    fuentes, citas = [], []
    for ruta, linea, texto, puntaje in lista:
        source_id = f"{ruta}#L{linea}"
        fuentes.append(CodeSource(source_id=source_id[:160], source_ref=ruta[:300],
                                  contenido=_recortar_contenido(texto or "(vacío)", "fragmento"), contenido_no_confiable=True))
        citas.append({"source_id": source_id[:160], "source_kind": "system_code", "source_ref": ruta[:300],
                      "namespace": "codigo", "chunk": max(0, (linea - 1) // codigo_sistema.LINEA_POR_FRAGMENTO),
                      "score": round(puntaje, 3), "backend": "local"})
    return CodeSearchResult(fuentes=fuentes, total=len(fuentes), origen="sistema", backend="local",
                            sources=citas, repositorio=codigo_sistema.origen(sistema_id))


def leer_archivo_codigo(ruta: str, sistema_id: str = "") -> CodeFileResult:
    """Lee un archivo de código o documentación del repositorio del sistema. La ruta es relativa a su raíz."""
    if not isinstance(ruta, str) or not ruta.strip() or len(ruta) > 300:
        raise ValueError("ruta debe contener entre 1 y 300 caracteres")
    raiz = _raiz(sistema_id)
    if raiz is None:
        return CodeFileResult(encontrado=False, motivo=_SIN_CODIGO[:300], repositorio={"tipo": "no_disponible"})
    archivo = codigo_sistema.leer(raiz, ruta)
    if archivo is None:
        return CodeFileResult(
            encontrado=False, motivo="La ruta no existe en el repositorio o no está permitida (código o documentación).",
            repositorio=codigo_sistema.origen(sistema_id),
        )
    return CodeFileResult(
        encontrado=True,
        archivo=CodeSource(
            source_id=archivo.ruta[:160], source_ref=archivo.ruta[:300],
            contenido=_recortar_contenido(archivo.texto, "archivo") or "(archivo vacío)", contenido_no_confiable=True,
        ),
        repositorio=codigo_sistema.origen(sistema_id),
    )


def buscar_referencias_codigo(termino: str, sistema_id: str = "") -> ReferenceSearchResult:
    """Búsqueda literal (sin distinguir mayúsculas) de un campo, constante o texto en todo el repositorio."""
    if not isinstance(termino, str) or "\n" in termino or not 2 <= len(termino.strip()) <= 80:
        raise ValueError("termino debe tener entre 2 y 80 caracteres en una sola línea")
    termino = termino.strip()
    raiz = _raiz(sistema_id)
    if raiz is None:
        return ReferenceSearchResult(termino=termino, coincidencias=[], total=0, archivos=[],
                                     repositorio={"tipo": "no_disponible"}, aviso=_SIN_CODIGO[:300])
    lista = codigo_sistema.buscar_literal(raiz, termino)
    lista_archivo: list[str] = []
    for ruta, _numero, _linea in lista:
        if ruta not in lista_archivo and len(lista_archivo) < MAXIMO_REFERENCIA:
            lista_archivo.append(ruta)
    coincidencia = [
        CodeReference(source_id=ruta[:160], source_ref=ruta[:300], linea=numero,
                      texto=linea.strip()[:300] or "(línea vacía)", contenido_no_confiable=True)
        for ruta, numero, linea in lista[:MAXIMO_REFERENCIA]
    ]
    return ReferenceSearchResult(
        termino=termino, coincidencias=coincidencia, total=len(lista), archivos=lista_archivo,
        recortado=len(lista) > len(coincidencia), repositorio=codigo_sistema.origen(sistema_id),
    )


def registrar_herramienta_codigo(servidor: FastMCP) -> None:
    """Herramientas propias del Asesor Técnico (código de solo lectura); la declara su definición."""
    servidor.tool(
        buscar_referencias_codigo, name="buscar_referencias_codigo", title="Buscar referencias en el código",
        description=(
            "Búsqueda literal en TODO el repositorio de código: devuelve cada archivo y línea donde aparece "
            "un campo, constante o texto (por ejemplo telefono, fechaNacimiento o NOTA_APROBACION). Úsala para encontrar los "
            "otros lugares que afecta un cambio. Busca también nombres alternativos (columnas, etiquetas)."
        ),
    )
    servidor.tool(
        consultar_codigo_demo, name="consultar_codigo_demo", title="Buscar en el repositorio de código",
        description=(
            "Búsqueda por palabras en el repositorio de código del sistema (solo lectura). Devuelve fragmentos de "
            "archivos de código o documentación con su ruta; úsala para ubicar pantallas, servicios o documentos "
            "relacionados con el cambio."
        ),
    )
    servidor.tool(
        leer_archivo_codigo, name="leer_archivo_codigo", title="Leer un archivo del repositorio de código",
        description=(
            "Abre un archivo concreto del repositorio (ruta relativa tal como la devuelven las búsquedas, por ejemplo "
            "README.md o src/services/notaService.ts) para revisar su contenido completo. Solo lectura."
        ),
    )


# Servidor del Asesor, armado desde su definición (que declara registrar_herramienta_codigo como extra).
technical_mcp = servidor_del_agente(AgentId.TECHNICAL_ADVISOR)
