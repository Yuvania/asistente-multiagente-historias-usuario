"""El código que revisa el Asesor Técnico: la copia de solo lectura del repositorio del sistema de la HU.

No hay un repositorio fijo: cada sistema registrado en la base tiene su enlace y su rama, y su copia vive en
``repositorio_sistema/<id>`` (la descarga y la mantiene al día ``SistemaService.asegurar_codigo``). Aquí solo
se lee texto: nada se importa, se ejecuta ni se escribe. Las rutas son relativas a la raíz del repositorio y
no pueden salir de ella.

La búsqueda en el código es por palabras (como lo haría una persona con el buscador del editor) más la
búsqueda literal y la lectura de archivos completos. No necesita un índice por sistema: sirve igual para un
sistema nuevo y se actualiza en cuanto se descarga el código.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from agentes.conocimiento.repositorio_codigo import (
    CARPETA_EXCLUIDA, MARCA_ORIGEN, MAXIMO_BYTE_ARCHIVO, PROJECT_ROOT, es_archivo_codigo,
)
from agentes.sistemas.conocimiento_sistema import palabra

logger = logging.getLogger(__name__)

CARPETA_SISTEMA = "repositorio_sistema"
LINEA_POR_FRAGMENTO = 60
_ID_VALIDO = re.compile(r"^[0-9a-fA-F-]{8,36}$")


class CodigoNoDisponibleError(RuntimeError):
    """El sistema no tiene una copia de su código (no se pudo descargar o la HU no tiene sistema)."""


@dataclass(frozen=True, slots=True)
class Archivo:
    ruta: str  # relativa a la raíz del repositorio, con «/»
    texto: str


def carpeta_relativa(sistema_id: str) -> str:
    if not _ID_VALIDO.fullmatch(str(sistema_id or "")):
        raise CodigoNoDisponibleError("La HU no tiene un sistema válido.")
    return f"{CARPETA_SISTEMA}/{sistema_id}"


def raiz_sistema(sistema_id: str, project_root: Path | None = None) -> Path:
    """Raíz de la copia del código del sistema; error si todavía no se descargó."""
    raiz = ((project_root or PROJECT_ROOT) / carpeta_relativa(sistema_id)).resolve()
    if raiz.is_symlink() or not (raiz / MARCA_ORIGEN).is_file():
        raise CodigoNoDisponibleError("El código de este sistema todavía no está disponible.")
    return raiz


def origen(sistema_id: str, project_root: Path | None = None) -> dict[str, Any]:
    """De dónde viene el código (para trazas): repositorio, rama, commit y cuándo se descargó."""
    try:
        raiz = raiz_sistema(sistema_id, project_root)
        dato = json.loads((raiz / MARCA_ORIGEN).read_text(encoding="utf-8"))
    except (CodigoNoDisponibleError, OSError, ValueError):
        return {"tipo": "no_disponible"}
    return {"tipo": "repositorio", **{clave: dato.get(clave) for clave in ("repositorio", "rama", "commit", "sincronizado_en")}}


def _es_ruta_segura(ruta: str) -> bool:
    if not isinstance(ruta, str) or not ruta or "\\" in ruta or ":" in ruta or ruta.startswith("/"):
        return False
    return not any(parte in {"", ".", ".."} for parte in PurePosixPath(ruta).parts)


def listar_archivo(raiz: Path) -> list[Archivo]:
    lista: list[Archivo] = []
    for ruta in sorted(raiz.rglob("*")):
        relativa = ruta.relative_to(raiz)
        if any(parte.startswith(".") or parte in CARPETA_EXCLUIDA for parte in relativa.parts[:-1]):
            continue
        if ruta.is_symlink() or not ruta.is_file() or not es_archivo_codigo(ruta.name):
            continue
        if ruta.stat().st_size > MAXIMO_BYTE_ARCHIVO:
            continue
        try:
            lista.append(Archivo(relativa.as_posix(), ruta.read_text(encoding="utf-8")))
        except (OSError, UnicodeError):
            logger.info("codigo_sistema_archivo_ilegible")
    return lista


def leer(raiz: Path, ruta: str) -> Archivo | None:
    """Un archivo de código o documentación por su ruta relativa; ``None`` si no existe o no está permitido."""
    relativa = (ruta or "").strip()
    while relativa.startswith("./"):  # solo el prefijo «./»; «../» se rechaza abajo, nunca se recorta
        relativa = relativa[2:]
    if not _es_ruta_segura(relativa) or not es_archivo_codigo(relativa):
        return None
    candidato = (raiz / relativa)
    try:
        resuelto = candidato.resolve()
    except OSError:
        return None
    if not resuelto.is_relative_to(raiz) or candidato.is_symlink() or not resuelto.is_file():
        return None
    if any(parte.startswith(".") or parte in CARPETA_EXCLUIDA for parte in PurePosixPath(relativa).parts[:-1]):
        return None
    if resuelto.stat().st_size > MAXIMO_BYTE_ARCHIVO:
        return None
    try:
        return Archivo(relativa, resuelto.read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        return None


def buscar_literal(raiz: Path, termino: str) -> list[tuple[str, int, str]]:
    """(ruta, número de línea, línea) donde aparece el término, sin distinguir mayúsculas."""
    buscado = termino.casefold()
    return [
        (archivo.ruta, numero, linea)
        for archivo in listar_archivo(raiz)
        for numero, linea in enumerate(archivo.texto.splitlines(), start=1)
        if buscado in linea.casefold()
    ]


def buscar_por_palabra(raiz: Path, consulta: str, limite: int) -> list[tuple[str, int, str, float]]:
    """Los fragmentos (ruta, línea inicial, texto, puntaje) con más palabras de la consulta.

    El nombre del archivo cuenta: «notaService» responde a «nota». Los documentos (README, docs) también.
    """
    buscada = palabra(consulta)
    if not buscada:
        return []
    candidato: list[tuple[str, int, str, float]] = []
    for archivo in listar_archivo(raiz):
        palabra_ruta = palabra(re.sub(r"([a-z])([A-Z])", r"\1 \2", archivo.ruta.replace("/", " ").replace(".", " ")))
        lista_linea = archivo.texto.splitlines()
        for inicio in range(0, max(len(lista_linea), 1), LINEA_POR_FRAGMENTO):
            texto = "\n".join(lista_linea[inicio:inicio + LINEA_POR_FRAGMENTO])
            encontrada = buscada & (palabra(re.sub(r"([a-z])([A-Z])", r"\1 \2", texto)) | palabra_ruta)
            if encontrada:
                candidato.append((archivo.ruta, inicio + 1, texto, len(encontrada) / len(buscada)))
    candidato.sort(key=lambda item: item[3], reverse=True)
    return candidato[:limite]
