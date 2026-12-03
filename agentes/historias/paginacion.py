"""Listado paginado de historias de trabajo: filtros, orden y página (estilo tabla paginada).

La pantalla de Historias de usuario no descarga todas las historias: pide una página con los filtros y recibe
solo un resumen de cada fila (número, título, estado, sistema y fecha de creación) y los datos del paginador.

Los filtros se aplican aquí, en el servidor, sobre las historias guardadas. El estado «firmada» (el último) y el
filtro de documentos (con adenda, con otros documentos) salen de los documentos, igual que en el resto de la aplicación. Con unos cientos de historias por año alcanza;
si el volumen crece mucho, los campos de filtro pueden pasar a columnas propias de la tabla ``historia``.
"""
from __future__ import annotations

import math
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from agentes.documentos.repositorio_documento import RESUMEN_VACIO

CANTIDAD_POR_PAGINA = (10, 25, 50, 100)
CANTIDAD_PREDETERMINADA = 10
ESTADO_FIRMADA = "firmada"
DOCUMENTO_CON_ADENDA = "con_adenda"
DOCUMENTO_CON_OTRO = "con_otro"
# Campos de la historia que viajan en cada fila: lo que muestra la tabla y lo que necesitan sus acciones.
CAMPO_FILA = ("id", "number", "title", "status", "system", "createdAt", "repositorySynced")


@dataclass(frozen=True, slots=True)
class FiltroHistoria:
    codigo: str = ""
    titulo: str = ""
    estado: str = ""
    sistema: str = ""
    anio: int | None = None
    documento: str = ""


def normalizar(texto: Any) -> str:
    """Sin tildes, sin mayúsculas y sin espacios de más: «Matrícula» y «matricula» coinciden."""
    base = unicodedata.normalize("NFD", str(texto or ""))
    return " ".join("".join(letra for letra in base if unicodedata.category(letra) != "Mn").casefold().split())


def cantidad_valida(cantidad: int | None) -> int:
    return cantidad if cantidad in CANTIDAD_POR_PAGINA else CANTIDAD_PREDETERMINADA


def _anio(historia: Mapping[str, Any]) -> int | None:
    texto = str(historia.get("createdAt") or "")[:4]
    return int(texto) if texto.isdigit() else None


def _estado_visible(historia: Mapping[str, Any], documento: Mapping[str, Any]) -> str:
    return ESTADO_FIRMADA if documento.get("firmada") else str(historia.get("status") or "")


def _cumple(historia: Mapping[str, Any], documento: Mapping[str, Any], filtro: FiltroHistoria) -> bool:
    if filtro.codigo and normalizar(filtro.codigo) not in normalizar(historia.get("number")):
        return False
    if filtro.titulo and normalizar(filtro.titulo) not in normalizar(historia.get("title")):
        return False
    if filtro.sistema and normalizar(filtro.sistema) != normalizar(historia.get("system")):
        return False
    if filtro.anio and _anio(historia) != filtro.anio:
        return False
    if filtro.documento == DOCUMENTO_CON_ADENDA and not int(documento.get("adendas") or 0):
        return False
    if filtro.documento == DOCUMENTO_CON_OTRO and not int(documento.get("otros") or 0):
        return False
    if filtro.estado:
        return _estado_visible(historia, documento) == filtro.estado
    return True


def paginar_historia(
    lista_historia: Iterable[Mapping[str, Any]],
    *,
    filtro: FiltroHistoria,
    pagina: int = 1,
    cantidad: int = CANTIDAD_PREDETERMINADA,
    resumen_documento: Mapping[str, Mapping[str, Any]] | None = None,
    campo_documento: str = "documentos",
) -> dict[str, Any]:
    """Una página de historias (las más recientes primero) con los datos del paginador.

    ``lista_historia`` llega ordenada por fecha de creación, de la más reciente a la más antigua.
    ``resumen_documento``: por id, si la HU está firmada y cuántas adendas y otros documentos tiene.
    """
    resumen_documento = resumen_documento or {}
    vacio = RESUMEN_VACIO
    lista = list(lista_historia)
    lista_anio = sorted({anio for anio in (_anio(item) for item in lista) if anio}, reverse=True)
    filtrada = [
        item for item in lista
        if _cumple(item, resumen_documento.get(str(item.get("id")), vacio), filtro)
    ]
    cantidad = cantidad_valida(cantidad)
    total = len(filtrada)
    cantidad_paginas = max(1, math.ceil(total / cantidad))
    pagina = min(max(1, pagina), cantidad_paginas)
    inicio = (pagina - 1) * cantidad
    registros = []
    for item in filtrada[inicio:inicio + cantidad]:
        fila = {campo: item.get(campo) for campo in CAMPO_FILA if campo in item}
        fila[campo_documento] = dict(resumen_documento.get(str(item.get("id")), vacio))
        registros.append(fila)
    return {
        "registros": registros,
        "paginaInfo": {
            "paginaActual": pagina, "cantidadPorPagina": cantidad, "cantidadPaginas": cantidad_paginas, "total": total,
        },
        "listaAnio": lista_anio,
    }
