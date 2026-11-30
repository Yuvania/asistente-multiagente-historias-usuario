"""Inicio de sesión con Microsoft Entra ID, versión de sesión y protección contra solicitudes de otros sitios."""
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from agentes.analista.api.errors import install_error_handlers
from agentes.analista.api.routes import historias, seguridad
from agentes.analista.memory.repositorio import RepositorioHU
from agentes.seguridad.clave import FirmaSesion
from agentes.seguridad.entra_service import ConfiguracionEntra, EntraService
from agentes.seguridad.repositorio_seguridad import RepositorioSeguridad

TENANT = "098b177b-bf99-4453-a745-24d6d0039c12"
ADMIN_OID = "11111111-1111-1111-1111-111111111111"
PO_OID = "22222222-2222-2222-2222-222222222222"


class _MsalDoble:
    """Hace lo que MSAL: arma el flujo y, con el código, entrega los datos del token de identidad."""

    def __init__(self):
        self.persona = {"oid": ADMIN_OID, "tid": TENANT, "name": "Administrador Prueba",
                        "preferred_username": "admin.prueba@historias.onmicrosoft.com"}
        self.numero = 0

    def initiate_auth_code_flow(self, scopes, redirect_uri, **_):
        self.numero += 1
        estado = f"estado-{self.numero}"
        return {"state": estado, "redirect_uri": redirect_uri,
                "auth_uri": f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/authorize?state={estado}"}

    def acquire_token_by_auth_code_flow(self, auth_code_flow, auth_response, **_):
        if auth_response.get("code") != "codigo-bueno":
            return {"error": "invalid_grant"}
        return {"id_token_claims": dict(self.persona)}


@pytest.fixture()
def entorno(tmp_path):
    repositorio = RepositorioHU(tmp_path / "entra.db")
    seguridad_repo = RepositorioSeguridad(repositorio.motor)
    seguridad_repo.inicializar("admin", "clave-inicial-1")
    msal = _MsalDoble()
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(seguridad.router, prefix="/api/analista")
    app.include_router(historias.router, prefix="/api/analista")
    app.state.seguridad = seguridad_repo
    app.state.repositorio = repositorio
    app.state.firma_sesion = FirmaSesion("semilla-prueba")
    app.state.autenticacion = "entra"
    app.state.entra = EntraService(ConfiguracionEntra(
        tenant_id=TENANT, client_id="cliente", client_secret="secreto", administrador_inicial_oid=ADMIN_OID,
        url_base="https://historias.example.com"), cliente=msal)
    return TestClient(app, base_url="https://historias.example.com"), seguridad_repo, msal


def _ingresar(cliente, codigo="codigo-bueno"):
    ida = cliente.get("/api/analista/sesion/entrar", follow_redirects=False)
    assert ida.status_code == 302 and ida.headers["location"].startswith("https://login.microsoftonline.com/")
    estado = parse_qs(urlparse(ida.headers["location"]).query)["state"][0]
    return cliente.get(f"/api/analista/sesion/callback?code={codigo}&state={estado}", follow_redirects=False)


def test_el_primer_ingreso_crea_al_administrador_inicial_y_deja_una_cookie_segura(entorno):
    cliente, seguridad_repo, _ = entorno
    assert cliente.get("/api/analista/sesion").json()["autenticacion"] == "entra"
    regreso = _ingresar(cliente)
    assert regreso.status_code == 302 and regreso.headers["location"] == "https://historias.example.com/"
    cookie = regreso.headers["set-cookie"]
    assert "historias_sesion=" in cookie and "HttpOnly" in cookie and "Secure" in cookie
    assert "samesite=lax" in cookie.lower()
    sesion = cliente.get("/api/analista/sesion").json()["usuario"]
    assert sesion["nombre"] == "Administrador Prueba" and sesion["origen"] == "entra"
    assert [rol["nombre"] for rol in sesion["roles"]] == ["Administrador"]


def test_otra_persona_entra_sin_roles_hasta_que_se_los_asignen(entorno):
    cliente, _, msal = entorno
    msal.persona = {**msal.persona, "oid": PO_OID, "name": "Product Owner Prueba",
                    "preferred_username": "po.prueba@historias.onmicrosoft.com"}
    _ingresar(cliente)
    sesion = cliente.get("/api/analista/sesion").json()["usuario"]
    assert sesion["roles"] == [] and sesion["acciones"] == []
    assert cliente.get("/api/analista/historias").status_code == 403


def test_el_regreso_debe_ser_del_mismo_navegador_y_del_directorio(entorno):
    cliente, _, msal = entorno
    # Sin la cookie del flujo (otro navegador o un enlace armado por un tercero) no se entra.
    otro = TestClient(cliente.app, base_url="https://historias.example.com")
    ida = cliente.get("/api/analista/sesion/entrar", follow_redirects=False)
    estado = parse_qs(urlparse(ida.headers["location"]).query)["state"][0]
    ajeno = otro.get(f"/api/analista/sesion/callback?code=codigo-bueno&state={estado}", follow_redirects=False)
    assert ajeno.headers["location"].endswith("/?error_sesion=estado")
    # Un código inválido o una cuenta de otro directorio tampoco.
    assert _ingresar(cliente, "codigo-malo").headers["location"].endswith("/?error_sesion=token")
    msal.persona = {**msal.persona, "tid": "otro-directorio"}
    assert _ingresar(cliente).headers["location"].endswith("/?error_sesion=directorio")
    # Si Microsoft rechaza (por ejemplo, la persona no está asignada a la aplicación).
    rechazo = cliente.get("/api/analista/sesion/callback?error=access_denied&state=x", follow_redirects=False)
    assert rechazo.headers["location"].endswith("/?error_sesion=rechazado")
    assert cliente.get("/api/analista/sesion").json()["usuario"] is None


def test_sin_conexion_con_microsoft_vuelve_al_ingreso_con_el_motivo(entorno):
    cliente, _, msal = entorno

    def sin_conexion(*_args, **_kwargs):
        raise ConnectionError("sin red")

    msal.initiate_auth_code_flow = sin_conexion
    ida = cliente.get("/api/analista/sesion/entrar", follow_redirects=False)
    assert ida.status_code == 302 and ida.headers["location"].endswith("/?error_sesion=conexion")


def test_con_microsoft_no_hay_contrasenas_locales(entorno):
    cliente, _, _ = entorno
    local = cliente.post("/api/analista/sesion", json={"usuario": "admin", "clave": "clave-inicial-1"})
    assert local.status_code == 400
    _ingresar(cliente)
    encabezado = {"X-Historias-Solicitud": "1"}
    nuevo = cliente.post("/api/analista/mantenimiento/usuarios", headers=encabezado,
                         json={"usuario": "luis", "nombre": "Luis", "clave": "clave-luis-1", "roles": []})
    assert nuevo.status_code == 400 and "Microsoft" in nuevo.json()["error"]["message"]


def test_con_cookie_un_cambio_sin_el_encabezado_de_la_aplicacion_se_rechaza(entorno):
    cliente, _, _ = entorno
    _ingresar(cliente)
    ruta = "/api/analista/historias/0b3f6f0e-52c8-4f0b-9c1e-6a1d2f3b4c77"
    historia = {"id": "0b3f6f0e-52c8-4f0b-9c1e-6a1d2f3b4c77", "title": "T", "status": "borrador"}
    assert cliente.put(ruta, json=historia).status_code == 403
    assert cliente.put(ruta, json=historia, headers={"X-Historias-Solicitud": "1"}).status_code == 200


def test_cerrar_sesion_invalida_el_token_y_cierra_tambien_en_microsoft(entorno):
    cliente, _, _ = entorno
    _ingresar(cliente)
    token = cliente.cookies.get("historias_sesion")
    salida = cliente.post("/api/analista/sesion/salir", headers={"X-Historias-Solicitud": "1"})
    assert salida.status_code == 200
    url = salida.json()["salida_url"]
    assert url.startswith(f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/logout?")
    assert "historias.example.com%2Fapi%2Fanalista%2Fsesion%2Fcallback" in url
    # Aunque alguien hubiera copiado el token, ya no vale.
    cliente.cookies.clear()
    assert cliente.get("/api/analista/sesion", headers={"Authorization": f"Bearer {token}"}).json()["usuario"] is None
    # Microsoft vuelve sin código después de cerrar sesión: se va al inicio.
    regreso = cliente.get("/api/analista/sesion/callback", follow_redirects=False)
    assert regreso.headers["location"] == "https://historias.example.com/"


def test_cambiar_la_contrasena_invalida_las_sesiones_locales(tmp_path):
    seguridad_repo = RepositorioSeguridad(RepositorioHU(tmp_path / "local.db").motor)
    seguridad_repo.inicializar("admin", "clave-inicial-1")
    firma = FirmaSesion("semilla")
    admin = seguridad_repo.listar_usuario()[0]
    token = firma.emitir(admin["id"], version=seguridad_repo.version_sesion(admin["id"]))
    assert firma.leer(token) == (admin["id"], 0)
    seguridad_repo.actualizar_usuario(admin["id"], clave="clave-nueva-123")
    assert seguridad_repo.version_sesion(admin["id"]) == 1


def test_sin_las_variables_de_microsoft_no_arranca(monkeypatch):
    from agentes.seguridad.entra_service import configuracion_desde_entorno, modo_autenticacion

    monkeypatch.setenv("AUTENTICACION", "entra")
    monkeypatch.delenv("ENTRA_CLIENT_SECRET", raising=False)
    monkeypatch.setenv("ENTRA_TENANT_ID", TENANT)
    monkeypatch.setenv("ENTRA_CLIENT_ID", "cliente")
    assert modo_autenticacion() == "entra"
    with pytest.raises(RuntimeError, match="ENTRA_CLIENT_SECRET"):
        configuracion_desde_entorno()
    monkeypatch.setenv("AUTENTICACION", "otra")
    with pytest.raises(RuntimeError):
        modo_autenticacion()
