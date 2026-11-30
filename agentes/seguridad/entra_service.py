"""Inicio de sesión con Microsoft Entra ID: Entra dice quién es la persona; la aplicación decide qué puede hacer.

Flujo de código con PKCE en el backend (MSAL Python), sin que el navegador vea ningún token de Microsoft:

1. ``iniciar``: arma la dirección de Microsoft y guarda el flujo (estado, nonce y verificador PKCE) en memoria,
   por diez minutos. El navegador se lleva solo el estado, en una cookie, para que el regreso sea del mismo
   navegador que empezó.
2. ``completar``: con el código que devuelve Microsoft, MSAL pide el token y valida estado, nonce, audiencia,
   emisor y vencimiento. Se exige además que la persona sea del directorio configurado.

Variables: ``AUTENTICACION=entra``, ``ENTRA_TENANT_ID``, ``ENTRA_CLIENT_ID``, ``ENTRA_CLIENT_SECRET`` y, para el
primer administrador, ``ENTRA_ADMIN_INICIAL_OID``. La dirección pública sale de ``ENTRA_URL_BASE`` o de
``RENDER_EXTERNAL_URL`` (Render la pone sola).
"""
from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import urlencode

logger = logging.getLogger(__name__)

AUTENTICACION_LOCAL = "local"
AUTENTICACION_ENTRA = "entra"
RUTA_CALLBACK = "/api/analista/sesion/callback"
_ALCANCE = ["User.Read"]
_VIGENCIA_FLUJO_SEGUNDO = 10 * 60
_MAXIMO_FLUJO = 500


class EntraError(Exception):
    """El inicio de sesión con Microsoft no se completó. ``codigo`` va en la dirección de regreso."""

    def __init__(self, codigo: str, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo


@dataclass(frozen=True)
class ConfiguracionEntra:
    tenant_id: str
    client_id: str
    client_secret: str
    administrador_inicial_oid: str = ""
    url_base: str = ""

    @property
    def autoridad(self) -> str:
        return f"https://login.microsoftonline.com/{self.tenant_id}"


def modo_autenticacion() -> str:
    valor = os.environ.get("AUTENTICACION", AUTENTICACION_LOCAL).strip().lower() or AUTENTICACION_LOCAL
    if valor not in {AUTENTICACION_LOCAL, AUTENTICACION_ENTRA}:
        raise RuntimeError(f"AUTENTICACION debe ser «{AUTENTICACION_LOCAL}» o «{AUTENTICACION_ENTRA}».")
    return valor


def configuracion_desde_entorno() -> ConfiguracionEntra:
    """Con ``AUTENTICACION=entra`` faltar una variable impide arrancar: es preferible a quedar sin seguridad."""
    faltante = [nombre for nombre in ("ENTRA_TENANT_ID", "ENTRA_CLIENT_ID", "ENTRA_CLIENT_SECRET")
                if not os.environ.get(nombre, "").strip()]
    if faltante:
        raise RuntimeError(f"AUTENTICACION=entra necesita {', '.join(faltante)}.")
    return ConfiguracionEntra(
        tenant_id=os.environ["ENTRA_TENANT_ID"].strip(),
        client_id=os.environ["ENTRA_CLIENT_ID"].strip(),
        client_secret=os.environ["ENTRA_CLIENT_SECRET"].strip(),
        administrador_inicial_oid=os.environ.get("ENTRA_ADMIN_INICIAL_OID", "").strip().lower(),
        url_base=(os.environ.get("ENTRA_URL_BASE") or os.environ.get("RENDER_EXTERNAL_URL") or "").strip().rstrip("/"),
    )


class ClienteMsal(Protocol):
    def initiate_auth_code_flow(self, scopes: list[str], redirect_uri: str, **kwargs: Any) -> dict[str, Any]: ...
    def acquire_token_by_auth_code_flow(self, auth_code_flow: dict[str, Any],
                                        auth_response: dict[str, Any], **kwargs: Any) -> dict[str, Any]: ...


def _cliente_msal(configuracion: ConfiguracionEntra) -> ClienteMsal:
    import msal

    return msal.ConfidentialClientApplication(
        configuracion.client_id, authority=configuracion.autoridad, client_credential=configuracion.client_secret,
    )


@dataclass(frozen=True)
class PersonaEntra:
    oid: str
    usuario: str
    nombre: str


class EntraService:
    def __init__(self, configuracion: ConfiguracionEntra, *, cliente: ClienteMsal | None = None) -> None:
        self.configuracion = configuracion
        self._cliente = cliente
        self._flujo: dict[str, tuple[float, dict[str, Any]]] = {}
        self._candado = threading.Lock()

    @property
    def cliente(self) -> ClienteMsal:
        if self._cliente is None:
            self._cliente = _cliente_msal(self.configuracion)
        return self._cliente

    def url_base(self, solicitada: str) -> str:
        """La dirección pública: la configurada o, en desarrollo, la de la solicitud."""
        return self.configuracion.url_base or solicitada.rstrip("/")

    def redireccion(self, url_base: str) -> str:
        return f"{url_base}{RUTA_CALLBACK}"

    def es_administrador_inicial(self, oid: str) -> bool:
        return bool(self.configuracion.administrador_inicial_oid) and oid.lower() == self.configuracion.administrador_inicial_oid

    # --- Paso 1: ir a Microsoft --------------------------------------------------------------------------
    def iniciar(self, url_base: str) -> tuple[str, str]:
        """(dirección de Microsoft, estado). El estado viaja en una cookie del navegador."""
        try:
            flujo = self.cliente.initiate_auth_code_flow(_ALCANCE, redirect_uri=self.redireccion(url_base),
                                                         prompt="select_account")
        except Exception as error:  # MSAL consulta a Microsoft al crearse; sin conexión, se avisa a la persona.
            logger.warning("entra_sin_conexion", extra={"event": "entra_sin_conexion", "error": type(error).__name__})
            raise EntraError("conexion", "No hubo conexión con Microsoft. Inténtelo de nuevo.") from error
        estado = flujo["state"]
        ahora = time.monotonic()
        with self._candado:
            self._limpiar(ahora)
            self._flujo[estado] = (ahora, flujo)
        return flujo["auth_uri"], estado

    def _limpiar(self, ahora: float) -> None:
        vencido = [clave for clave, (inicio, _) in self._flujo.items() if ahora - inicio > _VIGENCIA_FLUJO_SEGUNDO]
        for clave in vencido:
            self._flujo.pop(clave, None)
        while len(self._flujo) >= _MAXIMO_FLUJO:
            self._flujo.pop(next(iter(self._flujo)))

    # --- Paso 2: regreso de Microsoft ---------------------------------------------------------------------
    def completar(self, parametros: dict[str, str], estado_cookie: str) -> PersonaEntra:
        if parametros.get("error"):
            # Por ejemplo, la persona no está asignada a la aplicación o canceló.
            logger.warning("entra_rechazo", extra={"event": "entra_rechazo", "error": parametros.get("error")})
            raise EntraError("rechazado", "Microsoft no completó el inicio de sesión.")
        estado = parametros.get("state", "")
        if not estado or estado != estado_cookie:
            raise EntraError("estado", "El inicio de sesión no empezó en este navegador. Inténtelo de nuevo.")
        with self._candado:
            guardado = self._flujo.pop(estado, None)
        if guardado is None or time.monotonic() - guardado[0] > _VIGENCIA_FLUJO_SEGUNDO:
            raise EntraError("vencido", "El inicio de sesión tardó demasiado. Inténtelo de nuevo.")
        try:
            resultado = self.cliente.acquire_token_by_auth_code_flow(guardado[1], dict(parametros))
        except Exception as error:  # Sin conexión con Microsoft o una respuesta que MSAL no acepta.
            logger.warning("entra_sin_conexion", extra={"event": "entra_sin_conexion", "error": type(error).__name__})
            raise EntraError("conexion", "No hubo conexión con Microsoft. Inténtelo de nuevo.") from error
        if "error" in resultado:
            logger.warning("entra_token_fallido", extra={"event": "entra_token_fallido", "error": resultado.get("error")})
            raise EntraError("token", "Microsoft no entregó la identidad de la persona.")
        claims = resultado.get("id_token_claims") or {}
        if str(claims.get("tid", "")).lower() != self.configuracion.tenant_id.lower():
            raise EntraError("directorio", "La cuenta no pertenece al directorio de la aplicación.")
        oid = str(claims.get("oid", "")).lower()
        if not oid:
            raise EntraError("token", "Microsoft no entregó la identidad de la persona.")
        return PersonaEntra(
            oid=oid,
            usuario=str(claims.get("preferred_username") or claims.get("email") or oid)[:60],
            nombre=str(claims.get("name") or "")[:120],
        )

    # --- Cerrar sesión -----------------------------------------------------------------------------------
    def url_salida(self, url_base: str) -> str:
        """Cierra también la sesión de Microsoft. Vuelve por la dirección de regreso ya registrada."""
        destino = urlencode({"post_logout_redirect_uri": self.redireccion(url_base)})
        return f"{self.configuracion.autoridad}/oauth2/v2.0/logout?{destino}"
