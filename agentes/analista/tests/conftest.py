"""Keep automated tests isolated from credentials stored in env or the local .env file."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

# Sistema de prueba: su código es la copia incluida de Matrícula Demo (en producción, la copia descargada).
SISTEMA_DEMO = "00000000-0000-4000-8000-0000000000d0"
RAIZ_DEMO = Path(__file__).resolve().parents[3] / "ejemplos" / "matricula_demo"

_EXTERNAL_CREDENTIALS = (
    "OPENCODE_API_KEY",
    "OPENCODE_SERVER_PASSWORD",
    "AZURE_SEARCH_API_KEY",
    "DATABASE_URL",
    "ANALISTA_REPO_DB",
)


def pytest_sessionstart(session):
    # Empty env vars take precedence over BaseSettings' local .env file.
    for name in _EXTERNAL_CREDENTIALS:
        os.environ[name] = ""
    # Las pruebas usan MCP en memoria (mismo protocolo, sin subprocesos); los contratos stdio
    # se prueban aparte en tests/contract.
    os.environ["ANALISTA_MCP_TRANSPORTE"] = "memoria"


@pytest.fixture(autouse=True)
def _disable_external_service_credentials(monkeypatch):
    for name in _EXTERNAL_CREDENTIALS:
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("ANALISTA_MCP_TRANSPORTE", "memoria")


@pytest.fixture(autouse=True)
def _restore_knowledge_retriever():
    """Una prueba puede instalar un recuperador detrás de los servidores MCP; se restaura siempre."""
    from agentes.conocimiento import retrieval

    previous = retrieval._default_retriever
    yield
    retrieval._default_retriever = previous


@pytest.fixture(autouse=True)
def _restaurar_conocimiento_sistema():
    """El buscador del glosario, las reglas y las HU de cada sistema se crea con la base de cada prueba."""
    from agentes.sistemas import conocimiento_sistema

    conocimiento_sistema.establecer_conocimiento_sistema(None)
    yield
    conocimiento_sistema.establecer_conocimiento_sistema(None)


@pytest.fixture
def sistema_demo(monkeypatch):
    """La HU es del sistema de prueba: las herramientas del Asesor leen el código de Matrícula Demo."""
    from agentes.sistemas import codigo_sistema, contexto

    raiz_real, origen_real = codigo_sistema.raiz_sistema, codigo_sistema.origen
    monkeypatch.setattr(codigo_sistema, "raiz_sistema", lambda sistema_id, project_root=None:
                        RAIZ_DEMO if sistema_id == SISTEMA_DEMO else raiz_real(sistema_id, project_root))
    monkeypatch.setattr(codigo_sistema, "origen", lambda sistema_id, project_root=None:
                        {"tipo": "repositorio", "repositorio": "ejemplos/matricula_demo"} if sistema_id == SISTEMA_DEMO
                        else origen_real(sistema_id, project_root))
    marca = contexto._SISTEMA_EN_CURSO.set(SISTEMA_DEMO)
    yield SISTEMA_DEMO
    contexto._SISTEMA_EN_CURSO.reset(marca)


@pytest.fixture(autouse=True)
def _reintentos_sin_espera(monkeypatch):
    """Los reintentos automáticos esperan 2, 4 y 8 s: en las pruebas no se espera de verdad.
    Las pruebas de ``core/reintento.py`` revisan las esperas con su propia costura."""
    from agentes.analista.core import reintento

    async def sin_espera(_segundos):
        return None

    monkeypatch.setattr(reintento, "_dormir", sin_espera)


# --- Las mismas pruebas contra Azure SQL / SQL Server ------------------------------------------------------
# Con PRUEBA_SQLSERVER_URL (por ejemplo, el SQL Server del CI), toda base que una prueba pida como archivo SQLite
# se abre en ese servidor, vacío al empezar cada prueba. Así los repositorios se prueban igual en los dos motores.
_URL_SQLSERVER = os.environ.get("PRUEBA_SQLSERVER_URL", "").strip()


@pytest.fixture(autouse=True)
def _base_sqlserver(monkeypatch):
    if not _URL_SQLSERVER:
        yield
        return
    from sqlalchemy import MetaData

    from agentes.analista.memory import base_datos

    original = base_datos.normalizar_url

    def a_sqlserver(valor):
        texto = str(valor)
        return original(_URL_SQLSERVER if "://" not in texto or texto.startswith("sqlite") else texto)

    monkeypatch.setattr(base_datos, "normalizar_url", a_sqlserver)
    motor = base_datos.crear_motor(_URL_SQLSERVER)
    reflejo = MetaData()
    reflejo.reflect(motor)
    reflejo.drop_all(motor)
    yield
