"""Qué archivos se aceptan: PDF, Word (.docx) y Excel (.xlsx), sin macros y de hasta 10 MB.

Se revisa el contenido real del archivo, no solo su extensión: un PDF empieza con «%PDF-», y un .docx o
un .xlsx es un ZIP con su parte principal (word/document.xml o xl/workbook.xml). Un archivo con macros
(vbaProject.bin) se rechaza aunque venga con extensión .docx o .xlsx.
"""
from __future__ import annotations

import io
import os
import zipfile
from dataclasses import dataclass


@dataclass(frozen=True)
class FormatoDocumento:
    extension: str
    nombre: str
    tipo_contenido: str


FORMATO_PDF = FormatoDocumento(".pdf", "PDF", "application/pdf")
FORMATO_WORD = FormatoDocumento(
    ".docx", "Word", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
FORMATO_EXCEL = FormatoDocumento(
    ".xlsx", "Excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
LISTA_FORMATO = (FORMATO_PDF, FORMATO_WORD, FORMATO_EXCEL)
_POR_EXTENSION = {formato.extension: formato for formato in LISTA_FORMATO}
_PARTE_PRINCIPAL = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml"}

TAMANO_MAXIMO_MB_POR_DEFECTO = 10


class DocumentoInvalidoError(ValueError):
    """El archivo no se acepta. El mensaje explica por qué, en palabras de la persona usuaria."""

    def __init__(self, mensaje: str, *, demasiado_grande: bool = False) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.demasiado_grande = demasiado_grande


def tamano_maximo_bytes() -> int:
    try:
        megas = float(os.environ.get("DOCUMENTO_TAMANO_MAXIMO_MB", TAMANO_MAXIMO_MB_POR_DEFECTO))
    except ValueError:
        megas = TAMANO_MAXIMO_MB_POR_DEFECTO
    return int(max(megas, 0.1) * 1024 * 1024)


def extension_de(nombre: str) -> str:
    _, punto, extension = (nombre or "").rpartition(".")
    return f".{extension.lower()}" if punto else ""


def validar_documento(nombre: str, contenido: bytes) -> FormatoDocumento:
    """Devuelve el formato del archivo o lanza DocumentoInvalidoError."""
    if not contenido:
        raise DocumentoInvalidoError("El archivo está vacío.")
    maximo = tamano_maximo_bytes()
    if len(contenido) > maximo:
        raise DocumentoInvalidoError(
            f"El archivo pesa más de {maximo // (1024 * 1024)} MB. Redúzcalo (por ejemplo, exporte el PDF con menor "
            "calidad) e inténtelo de nuevo.", demasiado_grande=True)
    extension = extension_de(nombre)
    formato = _POR_EXTENSION.get(extension)
    if formato is None:
        if extension in {".docm", ".xlsm", ".dotm", ".xltm"}:
            raise DocumentoInvalidoError("No se aceptan archivos con macros. Guárdelo como .docx o .xlsx.")
        if extension in {".doc", ".xls"}:
            raise DocumentoInvalidoError("Ese formato es antiguo. Guárdelo como .docx o .xlsx.")
        raise DocumentoInvalidoError("Solo se aceptan archivos PDF, Word (.docx) o Excel (.xlsx).")
    if formato is FORMATO_PDF:
        if not contenido.startswith(b"%PDF-"):
            raise DocumentoInvalidoError("El archivo dice ser PDF, pero su contenido no lo es.")
        return formato
    _validar_office(contenido, formato)
    return formato


def _validar_office(contenido: bytes, formato: FormatoDocumento) -> None:
    if not contenido.startswith(b"PK\x03\x04"):
        raise DocumentoInvalidoError(f"El archivo dice ser {formato.nombre}, pero su contenido no lo es.")
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as archivo:
            lista_nombre = set(archivo.namelist())
    except zipfile.BadZipFile as exc:
        raise DocumentoInvalidoError(f"El archivo {formato.nombre} está dañado.") from exc
    if any(nombre.lower().endswith("vbaproject.bin") for nombre in lista_nombre):
        raise DocumentoInvalidoError("El archivo tiene macros. Guárdelo sin macros e inténtelo de nuevo.")
    if "[Content_Types].xml" not in lista_nombre or _PARTE_PRINCIPAL[formato.extension] not in lista_nombre:
        raise DocumentoInvalidoError(f"El archivo dice ser {formato.nombre}, pero su contenido no lo es.")


def nombre_seguro(nombre: str) -> str:
    """El nombre que se guarda y se muestra: sin rutas ni caracteres de control, de hasta 150 caracteres."""
    base = (nombre or "documento").replace("\\", "/").rsplit("/", 1)[-1]
    limpio = "".join(caracter for caracter in base if caracter.isprintable()).strip() or "documento"
    if len(limpio) <= 150:
        return limpio
    extension = extension_de(limpio)
    return limpio[: 150 - len(extension)] + extension
