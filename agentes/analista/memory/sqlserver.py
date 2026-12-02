"""Ajustes para Azure SQL Database (SQL Server). Las tablas se definen una sola vez, sin depender del motor.

- **Texto Unicode:** en SQL Server, ``VARCHAR`` guarda según la intercalación y puede perder caracteres fuera de
  Latin-1; aquí ``String`` y ``Text`` se crean como ``NVARCHAR``, igual que en MySQL/TiDB (utf8mb4) o SQLite.
- **Columnas nuevas:** SQL Server escribe ``ALTER TABLE … ADD`` sin la palabra ``COLUMN``.
- **Índice único con vacíos:** SQL Server admite un solo ``NULL`` en un índice único; los índices sobre columnas
  opcionales se filtran con ``WHERE … IS NOT NULL`` (por ejemplo, ``usuario.entra_oid``).

Se importa desde ``base_datos`` para que la compilación quede registrada antes de crear cualquier tabla.
"""
from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.engine import Dialect
from sqlalchemy.ext.compiler import compiles

DIALECTO_SQLSERVER = "mssql"


@compiles(String, DIALECTO_SQLSERVER)
def _string_unicode(tipo: String, compilador, **kw) -> str:
    # NVARCHAR admite hasta 4000 caracteres con largo fijo; más que eso, NVARCHAR(max).
    largo = tipo.length
    return f"NVARCHAR({largo})" if largo and largo <= 4000 else "NVARCHAR(max)"


@compiles(Text, DIALECTO_SQLSERVER)
def _texto_unicode(_tipo: Text, _compilador, **kw) -> str:
    return "NVARCHAR(max)"


def es_sqlserver(dialecto: Dialect) -> bool:
    return dialecto.name == DIALECTO_SQLSERVER


def agregar_columna_sql(dialecto: Dialect, tabla: str, columna: str, definicion: str) -> str:
    """``ALTER TABLE`` para agregar una columna, con la sintaxis de cada motor."""
    palabra = "ADD" if es_sqlserver(dialecto) else "ADD COLUMN"
    return f"ALTER TABLE {tabla} {palabra} {columna} {definicion}"


def indice_unico_opcional_sql(dialecto: Dialect, nombre: str, tabla: str, columna: str) -> str:
    """Índice único sobre una columna opcional: en SQL Server se excluyen los vacíos."""
    filtro = f" WHERE {columna} IS NOT NULL" if es_sqlserver(dialecto) else ""
    return f"CREATE UNIQUE INDEX {nombre} ON {tabla} ({columna}){filtro}"
