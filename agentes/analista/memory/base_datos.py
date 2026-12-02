"""Conexión a la base de datos del Repositorio de HU: Azure SQL Database, MySQL compatible (TiDB Cloud) o SQLite.

La URL llega por la variable de entorno ``DATABASE_URL`` (nunca se escribe en el repositorio ni en los logs).
Sin esa variable se usa un archivo SQLite local, útil para desarrollo y pruebas.

Azure SQL: ``mssql://usuario:clave@servidor.database.windows.net:1433/base`` (o ``mssql+pyodbc://``). Se usa el
controlador «ODBC Driver 18 for SQL Server» con cifrado obligatorio, salvo que la URL diga otra cosa.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path

import certifi
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url

# Registra los tipos Unicode y la sintaxis de SQL Server antes de crear cualquier tabla.
from agentes.analista.memory import sqlserver  # noqa: F401

CONTROLADOR_ODBC = "ODBC Driver 18 for SQL Server"

_lock = threading.Lock()
_engines: dict[str, Engine] = {}


def ruta_sqlite_por_defecto() -> Path:
    configurada = os.environ.get("ANALISTA_REPO_DB", "").strip()
    if configurada:
        return Path(configurada)
    return Path(__file__).resolve().parents[1] / "data" / "repositorio.db"


def url_desde_entorno() -> str:
    """URL de la base: DATABASE_URL (MySQL/TiDB) o, si no existe, el SQLite local."""
    url = os.environ.get("DATABASE_URL", "").strip()
    return url or f"sqlite:///{ruta_sqlite_por_defecto().as_posix()}"


def normalizar_url(valor: str | Path) -> URL:
    """Acepta rutas de archivo, ``mysql://``, ``mssql://`` y sus variantes con controlador; devuelve una URL de
    SQLAlchemy. A SQL Server le agrega el controlador ODBC y el cifrado si la URL no los trae."""
    texto = str(valor)
    if "://" not in texto:
        return make_url(f"sqlite:///{Path(texto).as_posix()}")
    url = make_url(texto)
    if url.drivername in ("mysql", "mariadb"):
        url = url.set(drivername="mysql+pymysql")
    if url.drivername in ("mssql", "sqlserver"):
        url = url.set(drivername="mssql+pyodbc")
    if url.drivername == "mssql+pyodbc":
        consulta = {"driver": CONTROLADOR_ODBC, "Encrypt": "yes", "TrustServerCertificate": "no", **url.query}
        url = url.set(query=consulta)
    return url


def crear_motor(valor: str | Path | None = None) -> Engine:
    """Motor compartido por URL. Pocas conexiones y reciclaje corto: el plan gratuito tiene poca memoria
    y TiDB Cloud puede cerrar conexiones inactivas (conviene reciclar antes de ~5 minutos)."""
    url = normalizar_url(valor if valor is not None else url_desde_entorno())
    clave = url.render_as_string(hide_password=False)
    with _lock:
        if clave in _engines:
            return _engines[clave]
        if url.get_backend_name() == "sqlite":
            if url.database and url.database != ":memory:":
                Path(url.database).parent.mkdir(parents=True, exist_ok=True)
            motor = create_engine(url, connect_args={"timeout": 5}, pool_pre_ping=True)
        elif url.get_backend_name() == "mssql":
            # Azure SQL Basic: pocas conexiones; reciclar antes de que Azure cierre las inactivas (30 min).
            # Sin setinputsizes: SQLAlchemy mandaría el texto de String como VARCHAR y SQL Server lo convertiría a
            # la página de códigos (el «−» llegaba como «–»). Así pyodbc lo manda como NVARCHAR, sin pérdida.
            motor = create_engine(
                url, connect_args={"timeout": 15}, use_setinputsizes=False,
                pool_size=2, max_overflow=1, pool_recycle=1200, pool_pre_ping=True, pool_timeout=15,
            )
        else:
            argumentos: dict = {}
            if os.environ.get("DATABASE_SSL", "1").strip().lower() not in ("0", "false", "no"):
                argumentos["ssl"] = {"ca": certifi.where()}
            motor = create_engine(
                url, connect_args={"connect_timeout": 10, **argumentos},
                pool_size=2, max_overflow=1, pool_recycle=240, pool_pre_ping=True, pool_timeout=10,
            )
        _engines[clave] = motor
        return motor
