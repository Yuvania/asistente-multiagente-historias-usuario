"""Cabeceras de seguridad para todas las respuestas, y la política de contenido (CSP) para la interfaz.

- ``X-Content-Type-Options: nosniff``: el navegador no adivina el tipo de un archivo (por ejemplo, un documento
  descargado no se ejecuta como script).
- ``X-Frame-Options: DENY`` y ``frame-ancestors 'none'``: ningún otro sitio puede mostrar la aplicación dentro
  de un marco (evita que engañen a la persona para que haga clic en algo sin saberlo).
- ``Referrer-Policy``: las direcciones internas no se filtran a otros sitios.
- ``Strict-Transport-Security``: con https (Render), el navegador ya no intenta entrar por http.
- ``Content-Security-Policy`` (solo en las páginas HTML): scripts solo de la aplicación (más el pequeño script
  del tema, por su huella SHA-256), estilos de la aplicación y de Google Fonts, y llamadas solo a la misma API.
  Microsoft se visita por navegación completa, así que no hace falta abrirle ``connect-src``.
- ``Cache-Control: no-store`` en la API: lo que devuelve (historias, documentos) no queda en cachés.
"""
from __future__ import annotations

import base64
import hashlib
import re
from pathlib import Path

from starlette.types import ASGIApp, Message, Receive, Scope, Send

_SCRIPT_EN_LINEA = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.DOTALL | re.IGNORECASE)


def huellas_de_scripts(index_html: Path | None) -> list[str]:
    """La huella ``sha256-…`` de cada script en línea del index compilado (hoy, el que aplica el tema)."""
    if index_html is None or not index_html.is_file():
        return []
    texto = index_html.read_text(encoding="utf-8")
    return [
        "'sha256-" + base64.b64encode(hashlib.sha256(contenido.encode("utf-8")).digest()).decode("ascii") + "'"
        for contenido in _SCRIPT_EN_LINEA.findall(texto)
    ]


def politica_de_contenido(lista_huella: list[str]) -> str:
    return "; ".join([
        "default-src 'self'",
        "script-src 'self' " + " ".join(lista_huella) if lista_huella else "script-src 'self'",
        # Los componentes usan el atributo style (React): por eso 'unsafe-inline' solo para estilos.
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src 'self' data: https://fonts.gstatic.com",
        "img-src 'self' data: blob:",
        "connect-src 'self'",
        "worker-src 'self' blob:",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ])


_CABECERA_COMUN = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
)
_HSTS = (b"strict-transport-security", b"max-age=31536000; includeSubDomains")


class CabecerasSeguridadMiddleware:
    """Middleware ASGI puro: no lee el cuerpo, así que no afecta las respuestas en flujo (avance de los agentes)."""

    def __init__(self, app: ASGIApp, *, index_html: Path | None = None) -> None:
        self.app = app
        self.csp = politica_de_contenido(huellas_de_scripts(index_html)).encode("ascii")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        encabezados = {clave.lower(): valor for clave, valor in scope.get("headers", [])}
        https = encabezados.get(b"x-forwarded-proto", b"").split(b",")[0].strip() == b"https" or scope.get("scheme") == "https"
        es_api = scope.get("path", "").startswith("/api/")

        async def enviar(mensaje: Message) -> None:
            if mensaje["type"] == "http.response.start":
                lista = list(mensaje.get("headers", []))
                presentes = {clave.lower() for clave, _ in lista}
                agregar = list(_CABECERA_COMUN) + ([_HSTS] if https else [])
                tipo = next((valor for clave, valor in lista if clave.lower() == b"content-type"), b"")
                if tipo.startswith(b"text/html"):
                    agregar.append((b"content-security-policy", self.csp))
                if es_api:
                    agregar.append((b"cache-control", b"no-store"))
                lista.extend((clave, valor) for clave, valor in agregar if clave not in presentes)
                mensaje = {**mensaje, "headers": lista}
            await send(mensaje)

        await self.app(scope, receive, enviar)
