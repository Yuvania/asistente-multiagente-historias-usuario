"""Cabeceras de seguridad y política de contenido (CSP)."""
import base64
import hashlib

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient

from agentes.analista.api.cabeceras import CabecerasSeguridadMiddleware, huellas_de_scripts

SCRIPT = "\n      document.documentElement.setAttribute('data-theme', 'light');\n    "


def _app(tmp_path):
    index = tmp_path / "index.html"
    index.write_text(f'<html><head><script>{SCRIPT}</script><script type="module" src="/assets/a.js"></script>'
                     "</head><body></body></html>", encoding="utf-8")
    app = FastAPI()
    app.add_middleware(CabecerasSeguridadMiddleware, index_html=index)

    @app.get("/")
    def pagina() -> HTMLResponse:
        return HTMLResponse(index.read_text(encoding="utf-8"))

    @app.get("/api/analista/dato")
    def dato() -> dict:
        return {"ok": True}

    return TestClient(app)


def test_la_csp_permite_solo_el_script_del_tema_por_su_huella(tmp_path):
    huella = "'sha256-" + base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode() + "'"
    assert huellas_de_scripts(tmp_path / "no-existe.html") == []
    respuesta = _app(tmp_path).get("/")
    csp = respuesta.headers["content-security-policy"]
    assert f"script-src 'self' {huella}" in csp
    assert "frame-ancestors 'none'" in csp and "object-src 'none'" in csp and "connect-src 'self'" in csp
    assert "unsafe-inline" not in csp.split("script-src")[1].split(";")[0]
    assert respuesta.headers["x-frame-options"] == "DENY"
    assert respuesta.headers["x-content-type-options"] == "nosniff"
    assert "strict-transport-security" not in respuesta.headers  # http: sin HSTS


def test_la_api_no_se_guarda_en_cache_y_con_https_hay_hsts(tmp_path):
    respuesta = _app(tmp_path).get("/api/analista/dato", headers={"X-Forwarded-Proto": "https"})
    assert respuesta.headers["cache-control"] == "no-store"
    assert respuesta.headers["strict-transport-security"].startswith("max-age=31536000")
    assert "content-security-policy" not in respuesta.headers  # JSON: la CSP es para las páginas
