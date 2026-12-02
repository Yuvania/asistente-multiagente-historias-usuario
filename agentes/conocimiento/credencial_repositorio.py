"""Acceso de solo lectura a repositorios privados: una credencial por proveedor, nunca por sistema ni en la URL.

La credencial sale de las variables de entorno (en producción, de Key Vault) y se le pasa a git como
encabezado de autorización por variables de entorno del proceso (``GIT_CONFIG_*``), limitado al dominio del
repositorio. Así no queda en la URL, en la línea de comandos, en los registros, en la base ni en la copia.

Proveedores:

- **Azure DevOps** (``dev.azure.com`` o ``*.visualstudio.com``):
  1. ``REPOSITORIO_AZURE_DEVOPS_CON_ENTRA=true``: la identidad de la aplicación en Entra ID (las mismas
     ``ENTRA_TENANT_ID``, ``ENTRA_CLIENT_ID`` y ``ENTRA_CLIENT_SECRET`` del inicio de sesión) pide un token para
     Azure DevOps. No hay token que rotar a mano. La aplicación debe estar agregada a la organización de Azure
     DevOps con permiso de lectura en el proyecto.
  2. ``REPOSITORIO_TOKEN_AZURE_DEVOPS``: un token personal (PAT) con permiso «Code (Read)».
- **GitHub** (``github.com``): ``REPOSITORIO_TOKEN_GITHUB``, un token *fine-grained* con «Contents: Read-only»
  solo sobre los repositorios necesarios.

Un repositorio público no necesita nada.
"""
from __future__ import annotations

import base64
import logging
import os
from dataclasses import dataclass
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)

AZURE_DEVOPS = "azure_devops"
GITHUB = "github"
NOMBRE_PROVEEDOR = {AZURE_DEVOPS: "Azure DevOps", GITHUB: "GitHub"}
VARIABLE_TOKEN = {AZURE_DEVOPS: "REPOSITORIO_TOKEN_AZURE_DEVOPS", GITHUB: "REPOSITORIO_TOKEN_GITHUB"}
VARIABLE_ENTRA_DEVOPS = "REPOSITORIO_AZURE_DEVOPS_CON_ENTRA"
# Recurso de Azure DevOps en Entra ID (identificador fijo publicado por Microsoft).
ALCANCE_AZURE_DEVOPS = "499b84ac-1321-427f-aa17-267ca6975798/.default"


class CredencialRepositorioError(RuntimeError):
    """No se pudo obtener la credencial (por ejemplo, Entra ID rechazó la identidad). Mensaje seguro."""


@dataclass(frozen=True, slots=True)
class Credencial:
    proveedor: str
    origen: str  # token | entra
    encabezado: str  # «Authorization: …»; nunca se registra ni se muestra


def proveedor(url: str) -> str | None:
    host = (urlsplit(url).hostname or "").lower()
    if host == "dev.azure.com" or host.endswith(".visualstudio.com"):
        return AZURE_DEVOPS
    if host == "github.com":
        return GITHUB
    return None


def _basico(usuario: str, clave: str) -> str:
    return "Authorization: Basic " + base64.b64encode(f"{usuario}:{clave}".encode()).decode()


def _activo(nombre: str) -> bool:
    return os.environ.get(nombre, "").strip().lower() in {"1", "true", "si", "sí", "yes"}


def _token_entra_para_devops() -> str:
    """Token de la identidad de la aplicación (client credentials) para leer Azure DevOps."""
    faltante = [nombre for nombre in ("ENTRA_TENANT_ID", "ENTRA_CLIENT_ID", "ENTRA_CLIENT_SECRET")
                if not os.environ.get(nombre, "").strip()]
    if faltante:
        raise CredencialRepositorioError("Falta configurar la identidad de la aplicación en Entra ID.")
    import msal

    cliente = msal.ConfidentialClientApplication(
        os.environ["ENTRA_CLIENT_ID"].strip(),
        authority=f"https://login.microsoftonline.com/{os.environ['ENTRA_TENANT_ID'].strip()}",
        client_credential=os.environ["ENTRA_CLIENT_SECRET"].strip(),
    )
    resultado = cliente.acquire_token_for_client(scopes=[ALCANCE_AZURE_DEVOPS])
    token = (resultado or {}).get("access_token")
    if not token:
        # Solo el código del error de Entra ID, nunca el detalle (puede traer identificadores internos).
        logger.warning("token_devops_rechazado", extra={"event": "token_devops_rechazado",
                                                        "error": str((resultado or {}).get("error"))[:60]})
        raise CredencialRepositorioError("Entra ID no entregó acceso a Azure DevOps para la aplicación.")
    return token


def credencial_para(url: str) -> Credencial | None:
    """La credencial del proveedor del repositorio, o ``None`` si no hay (repositorio público)."""
    tipo = proveedor(url)
    if tipo == AZURE_DEVOPS:
        if _activo(VARIABLE_ENTRA_DEVOPS):
            return Credencial(AZURE_DEVOPS, "entra", f"Authorization: Bearer {_token_entra_para_devops()}")
        token = os.environ.get(VARIABLE_TOKEN[AZURE_DEVOPS], "").strip()
        return Credencial(AZURE_DEVOPS, "token", _basico("", token)) if token else None
    if tipo == GITHUB:
        token = os.environ.get(VARIABLE_TOKEN[GITHUB], "").strip()
        return Credencial(GITHUB, "token", _basico("x-access-token", token)) if token else None
    return None


def entorno_git(url: str, credencial: Credencial | None) -> dict[str, str]:
    """Variables para que git envíe la credencial solo a ese dominio (no aparece en la línea de comandos)."""
    if credencial is None:
        return {}
    partes = urlsplit(url)
    return {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": f"http.{partes.scheme}://{partes.hostname}/.extraHeader",
        "GIT_CONFIG_VALUE_0": credencial.encabezado,
    }


def mensaje_sin_acceso(url: str, credencial: Credencial | None) -> str:
    """Qué decirle a la persona cuando el repositorio rechaza la descarga (sin URL ni detalle de git)."""
    tipo = proveedor(url)
    nombre = NOMBRE_PROVEEDOR.get(tipo or "", "este proveedor")
    if credencial is None:
        if tipo is None:
            return "Sin acceso al repositorio: parece privado y no hay credenciales para este proveedor."
        return f"Sin acceso al repositorio: parece privado y falta la credencial de {nombre}."
    return f"Sin acceso al repositorio: la credencial de {nombre} no tiene permiso de lectura o venció."


def estado_credencial() -> dict[str, str]:
    """Qué hay configurado, sin revelar nada (para Observabilidad y la documentación)."""
    return {
        "azure_devops": "entra" if _activo(VARIABLE_ENTRA_DEVOPS)
        else "token" if os.environ.get(VARIABLE_TOKEN[AZURE_DEVOPS], "").strip() else "ninguna",
        "github": "token" if os.environ.get(VARIABLE_TOKEN[GITHUB], "").strip() else "ninguna",
    }
