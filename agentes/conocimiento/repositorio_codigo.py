"""Descarga de solo lectura del repositorio de código de un sistema.

Cada sistema registrado en Mantenimiento › Sistemas tiene su repositorio; ``SistemaService.asegurar_codigo``
lo descarga aquí, en ``repositorio_sistema/<id>``, con un clon superficial. Se conservan únicamente archivos de
código y documentación (ver ``EXTENSION_PERMITIDA``), se elimina el historial de Git y se deja una marca con el
origen. Nada del repositorio se importa ni se ejecuta: solo se lee como texto.

``ejemplos/matricula_demo`` es la copia incluida del sistema de ejemplo: se usa para generar sus fuentes al
crear una base nueva sin esperar la descarga.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlsplit, urlunsplit

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAIZ_PREDETERMINADA = "ejemplos/matricula_demo"
RAIZ_SINCRONIZADA = "repositorio_codigo"
MARCA_ORIGEN = ".origen-repositorio.json"
# Código (Python, TypeScript/JavaScript, C#) y documentación. Nunca configuración, binarios ni dependencias.
EXTENSION_PERMITIDA = frozenset({".py", ".md", ".ts", ".tsx", ".js", ".jsx", ".cs"})
# Carpetas generadas o de dependencias: no son código del sistema y pueden pesar mucho.
CARPETA_EXCLUIDA = frozenset({"node_modules", "dist", "build", "bin", "obj", "__pycache__", "coverage"})
MAXIMO_ARCHIVO = 400
MAXIMO_BYTE_ARCHIVO = 200_000
TIEMPO_CLON_SEGUNDO = 90
_RAMA_VALIDA = re.compile(r"^[A-Za-z0-9._/-]{1,100}$")


class RepositorioCodigoError(RuntimeError):
    """Error seguro: nunca incluye la URL completa ni la salida de git."""


@dataclass(frozen=True, slots=True)
class ResultadoSincronizacion:
    sincronizado: bool
    raiz: str
    detalle: str
    commit: str | None = None


def raiz_codigo_relativa(project_root: Path | None = None) -> str:
    """Raíz (relativa al proyecto) del código que revisa el Asesor en este momento."""
    root = (project_root or PROJECT_ROOT).resolve()
    destino = root / RAIZ_SINCRONIZADA
    if not destino.is_symlink() and (destino / MARCA_ORIGEN).is_file():
        return RAIZ_SINCRONIZADA
    return RAIZ_PREDETERMINADA


def prefijo_codigo(project_root: Path | None = None) -> str:
    return raiz_codigo_relativa(project_root) + "/"


def prefijo_codigo_conocido() -> tuple[str, ...]:
    """Prefijos que pueden existir en el índice: el ejemplo incluido y el repositorio sincronizado."""
    return (RAIZ_PREDETERMINADA + "/", RAIZ_SINCRONIZADA + "/")


def es_archivo_codigo(nombre: str) -> bool:
    """Extensión permitida y no es una declaración de tipos generada (``.d.ts``)."""
    return PurePosixPath(nombre).suffix in EXTENSION_PERMITIDA and not nombre.endswith(".d.ts")


def es_ruta_codigo(ruta: str, project_root: Path | None = None) -> bool:
    """Una referencia de código válida: relativa, sin traversal, extensión permitida y dentro de la raíz activa."""
    if not isinstance(ruta, str) or not ruta or "\\" in ruta or ":" in ruta or ruta.startswith("/"):
        return False
    parte = PurePosixPath(ruta).parts
    if any(item in {"", ".", ".."} for item in parte):
        return False
    return ruta.startswith(prefijo_codigo(project_root)) and es_archivo_codigo(ruta)


def origen_repositorio(project_root: Path | None = None) -> dict[str, Any]:
    """Describe de dónde viene el código que revisa el Asesor (para trazas y para la interfaz)."""
    root = (project_root or PROJECT_ROOT).resolve()
    if raiz_codigo_relativa(root) == RAIZ_SINCRONIZADA:
        try:
            dato = json.loads((root / RAIZ_SINCRONIZADA / MARCA_ORIGEN).read_text(encoding="utf-8"))
            if isinstance(dato, dict):
                return {"tipo": "repositorio", **{k: dato.get(k) for k in ("repositorio", "rama", "commit", "sincronizado_en")}}
        except (OSError, ValueError) as exc:
            logger.warning("repositorio_codigo_marca_invalida", extra={"event": "repositorio_codigo_marca_invalida", "error": type(exc).__name__})
    return {"tipo": "ejemplo_incluido", "repositorio": RAIZ_PREDETERMINADA}


def validar_url(url: str) -> str:
    if not isinstance(url, str) or not url.strip():
        raise RepositorioCodigoError("La URL del repositorio está vacía.")
    url = url.strip()
    partes = urlsplit(url)
    if partes.scheme != "https" or not partes.hostname:
        raise RepositorioCodigoError("El repositorio debe indicarse con una URL https.")
    if partes.password:
        # Las credenciales nunca viajan en la URL: quedarían en logs y en la configuración.
        raise RepositorioCodigoError("La URL del repositorio no debe incluir credenciales.")
    if partes.query or partes.fragment:
        raise RepositorioCodigoError("La URL del repositorio no debe incluir parámetros.")
    if partes.username:
        # Azure DevOps copia el enlace como «https://organizacion@dev.azure.com/...»: el usuario sobra (no es
        # una clave) y se quita; el acceso a un repositorio privado lo da la credencial del proveedor.
        host = partes.hostname + (f":{partes.port}" if partes.port else "")
        url = urlunsplit((partes.scheme, host, partes.path, "", ""))
    return url


def nombre_publico(url: str) -> str:
    partes = urlsplit(url)
    ruta = partes.path.removesuffix(".git").strip("/")
    return f"{partes.hostname}/{ruta}"


class RepositorioSinAccesoError(RepositorioCodigoError):
    """El repositorio rechazó la descarga: es privado y falta la credencial, o la credencial no alcanza."""


# Lo que dice git cuando el repositorio pide acceso (privado) o la credencial no sirve.
_SIN_ACCESO = ("authentication failed", "could not read username", "403", "401", "repository not found",
               "not found", "tf401019", "access denied", "permission denied", "terminal prompts disabled")


def _ejecutar_git(argumento: list[str], *, cwd: Path | None = None, extra: dict[str, str] | None = None,
                  mensaje_sin_acceso: str | None = None) -> str:
    entorno = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", "/tmp"),
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_LFS_SKIP_SMUDGE": "1",
    }
    for clave in ("HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "GIT_SSL_CAINFO", "SSL_CERT_FILE"):
        if clave in os.environ:
            entorno[clave] = os.environ[clave]
    entorno.update(extra or {})
    try:
        resultado = subprocess.run(
            ["git", *argumento], cwd=cwd, env=entorno, capture_output=True, text=True,
            timeout=TIEMPO_CLON_SEGUNDO, check=False,
        )
    except FileNotFoundError as exc:
        raise RepositorioCodigoError("git no está instalado en el entorno.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RepositorioCodigoError("La descarga del repositorio superó el tiempo permitido.") from exc
    if resultado.returncode != 0:
        salida = (resultado.stderr or "").casefold()
        if mensaje_sin_acceso and any(marca in salida for marca in _SIN_ACCESO) and "remote branch" not in salida:
            raise RepositorioSinAccesoError(mensaje_sin_acceso)
        raise RepositorioCodigoError("git no pudo descargar el repositorio (revise URL, rama y visibilidad).")
    return resultado.stdout.strip()


def _tiene_texto(ruta: Path) -> bool:
    """Solo texto UTF-8 con contenido: los archivos vacíos o binarios no aportan evidencia."""
    try:
        return bool(ruta.read_text(encoding="utf-8").strip())
    except (OSError, UnicodeError):
        return False


def _depurar(directorio: Path) -> int:
    """Deja solo código y documentación de tamaño acotado; borra enlaces, binarios, dependencias e historial."""
    shutil.rmtree(directorio / ".git", ignore_errors=True)
    conservado = 0
    for actual, carpeta, archivo in os.walk(directorio, topdown=True, followlinks=False):
        ruta_actual = Path(actual)
        for nombre in list(carpeta):
            ruta = ruta_actual / nombre
            if ruta.is_symlink() or nombre.startswith(".") or nombre in CARPETA_EXCLUIDA:
                carpeta.remove(nombre)
                if ruta.is_symlink():
                    ruta.unlink()
                else:
                    shutil.rmtree(ruta, ignore_errors=True)
        for nombre in archivo:
            ruta = ruta_actual / nombre
            permitido = (
                not ruta.is_symlink()
                and ruta.is_file()
                and es_archivo_codigo(nombre)
                and 0 < ruta.stat().st_size <= MAXIMO_BYTE_ARCHIVO
                and conservado < MAXIMO_ARCHIVO
                and _tiene_texto(ruta)
            )
            if permitido:
                conservado += 1
            else:
                ruta.unlink()
    return conservado


def sincronizar(
    url: str, rama: str = "main", *, project_root: Path | None = None, destino_relativo: str = RAIZ_SINCRONIZADA,
) -> ResultadoSincronizacion:
    """Descarga el repositorio en ``destino_relativo`` (por defecto ``repositorio_codigo/``); si falla, conserva
    la versión anterior. La pantalla Sistemas usa un destino propio por sistema."""
    root = (project_root or PROJECT_ROOT).resolve()
    url = validar_url(url)
    if not _RAMA_VALIDA.fullmatch(rama or "") or rama.startswith("-") or ".." in rama:
        raise RepositorioCodigoError("La rama indicada no es válida.")
    destino = root / destino_relativo
    if PurePosixPath(destino_relativo).is_absolute() or ".." in PurePosixPath(destino_relativo).parts:
        raise RepositorioCodigoError("La carpeta de destino no es válida.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.is_symlink():
        raise RepositorioCodigoError("La carpeta del repositorio no puede ser un enlace simbólico.")
    from agentes.conocimiento.credencial_repositorio import (
        CredencialRepositorioError, credencial_para, entorno_git, mensaje_sin_acceso,
    )

    try:
        credencial = credencial_para(url)  # repositorios privados: una credencial por proveedor
    except CredencialRepositorioError as exc:
        raise RepositorioSinAccesoError(f"Sin acceso al repositorio: {exc}") from exc
    temporal = Path(tempfile.mkdtemp(prefix=".repositorio_codigo_", dir=root))
    try:
        clon = temporal / "clon"
        _ejecutar_git([
            "-c", "core.symlinks=false", "-c", "protocol.file.allow=never", "-c", "protocol.ext.allow=never",
            "clone", "--depth", "1", "--single-branch", "--no-tags", "--branch", rama, "--", url, str(clon),
        ], extra=entorno_git(url, credencial), mensaje_sin_acceso=mensaje_sin_acceso(url, credencial))
        commit = _ejecutar_git(["rev-parse", "HEAD"], cwd=clon)
        cantidad = _depurar(clon)
        if cantidad == 0:
            raise RepositorioCodigoError("El repositorio no contiene archivos de código o documentación que revisar.")
        (clon / MARCA_ORIGEN).write_text(json.dumps({
            "repositorio": nombre_publico(url),
            "rama": rama,
            "commit": commit[:40],
            "archivos": cantidad,
            "sincronizado_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        respaldo = temporal / "anterior"
        if destino.exists():
            destino.rename(respaldo)
        clon.rename(destino)
        return ResultadoSincronizacion(True, destino_relativo, f"{cantidad} archivos de {nombre_publico(url)}@{rama}", commit[:40])
    finally:
        shutil.rmtree(temporal, ignore_errors=True)
