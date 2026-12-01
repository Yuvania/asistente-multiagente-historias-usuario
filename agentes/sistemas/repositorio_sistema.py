"""Tablas de los sistemas y de sus fuentes (glosario, reglas y mapa de módulos).

Un sistema se registra con su repositorio de código. Sus fuentes nacen como propuesta automática desde el
código y el Product Owner las aprueba, edita o descarta. Solo un sistema publicado (``activo``) aparece al
crear una historia de usuario.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Column, Index, Integer, MetaData, String, Table, Text, UniqueConstraint, delete, func, insert, select, update,
)
from sqlalchemy.dialects import mysql

ESTADO_SISTEMA_BORRADOR = "borrador"  # registrado, nunca publicado
ESTADO_SISTEMA_ACTIVO = "activo"  # publicado: aparece al crear una HU

ESTADO_FUENTE_POR_REVISAR = "por_revisar"
ESTADO_FUENTE_APROBADA = "aprobada"
ESTADO_FUENTE_DESCARTADA = "descartada"
ESTADO_FUENTE_CAMBIO = "cambio"  # aprobada, pero el código ya dice otra cosa
LISTA_ESTADO_PENDIENTE = (ESTADO_FUENTE_POR_REVISAR, ESTADO_FUENTE_CAMBIO)

_metadata = MetaData()
_Largo = Text().with_variant(mysql.MEDIUMTEXT(), "mysql")

sistema = Table(
    "sistema", _metadata,
    Column("id", String(36), primary_key=True),
    Column("nombre", String(120), nullable=False),
    Column("descripcion", String(500)),
    Column("repositorio_url", String(300)),
    Column("rama", String(100)),
    Column("estado", String(20), nullable=False),
    Column("commit_codigo", String(40)),
    Column("revisado_en", String(40)),  # última lectura del código
    Column("publicado_en", String(40)),
    Column("publicado_por", String(120)),
    Column("creado_por", String(120)),
    Column("creado_en", String(40), nullable=False),
    UniqueConstraint("nombre", name="uq_sistema_nombre"),
)

fuente_sistema = Table(
    "fuente_sistema", _metadata,
    Column("id", String(36), primary_key=True),
    Column("sistema_id", String(36), nullable=False),
    Column("tipo", String(20), nullable=False),  # glosario | regla | modulo
    Column("clave", String(160), nullable=False),
    Column("simbolo", String(160)),  # nombre en el código con el que se compara al revisar
    Column("titulo", String(200), nullable=False),
    Column("texto", _Largo, nullable=False),
    Column("evidencia", String(300), nullable=False),  # «ruta · símbolo»
    Column("valor", _Largo),  # valor aprobado (para avisar si el código cambia)
    Column("valor_codigo", _Largo),  # valor que tiene hoy el código cuando difiere del aprobado
    Column("confianza", Integer, nullable=False),
    Column("estado", String(20), nullable=False),
    Column("origen", String(20), nullable=False),  # codigo | carga_inicial | manual
    Column("revisado_por", String(120)),
    Column("revisado_en", String(40)),
    Column("creado_en", String(40), nullable=False),
    UniqueConstraint("sistema_id", "tipo", "clave", name="uq_fuente_sistema_clave"),
    Index("ix_fuente_sistema_sistema", "sistema_id"),
)

_S = sistema.c
_F = fuente_sistema.c


def ahora() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class RepositorioSistema:
    def __init__(self, motor) -> None:
        self.motor = motor
        _metadata.create_all(motor)

    # --- Sistemas ----------------------------------------------------------------------------------
    def insertar_sistema(self, datos: dict[str, Any]) -> dict[str, Any]:
        fila = {"id": str(uuid.uuid4()), "estado": ESTADO_SISTEMA_BORRADOR, "creado_en": ahora(), **datos}
        with self.motor.begin() as conexion:
            conexion.execute(insert(sistema).values(**fila))
        return self.obtener_sistema(fila["id"])

    def obtener_sistema(self, sistema_id: str) -> dict[str, Any] | None:
        with self.motor.connect() as conexion:
            fila = conexion.execute(select(sistema).where(_S.id == sistema_id)).first()
        return dict(fila._mapping) if fila else None

    def existe_nombre(self, nombre: str) -> bool:
        with self.motor.connect() as conexion:
            consulta = select(_S.id).where(func.lower(_S.nombre) == nombre.casefold()).limit(1)
            return conexion.execute(consulta).first() is not None

    def listar_sistema(self) -> list[dict[str, Any]]:
        with self.motor.connect() as conexion:
            return [dict(fila._mapping) for fila in conexion.execute(select(sistema).order_by(_S.nombre))]

    def actualizar_sistema(self, sistema_id: str, **valor: Any) -> None:
        with self.motor.begin() as conexion:
            conexion.execute(update(sistema).where(_S.id == sistema_id).values(**valor))

    def hay_sistema(self) -> bool:
        with self.motor.connect() as conexion:
            return conexion.execute(select(_S.id).limit(1)).first() is not None

    # --- Fuentes -----------------------------------------------------------------------------------
    def listar_fuente(self, sistema_id: str, tipo: str | None = None) -> list[dict[str, Any]]:
        consulta = select(fuente_sistema).where(_F.sistema_id == sistema_id)
        if tipo:
            consulta = consulta.where(_F.tipo == tipo)
        consulta = consulta.order_by(_F.tipo, _F.clave)
        with self.motor.connect() as conexion:
            return [dict(fila._mapping) for fila in conexion.execute(consulta)]

    def obtener_fuente(self, sistema_id: str, fuente_id: str) -> dict[str, Any] | None:
        with self.motor.connect() as conexion:
            fila = conexion.execute(
                select(fuente_sistema).where(_F.sistema_id == sistema_id, _F.id == fuente_id)).first()
        return dict(fila._mapping) if fila else None

    def insertar_fuente(self, lista: list[dict[str, Any]]) -> None:
        if not lista:
            return
        momento = ahora()
        # Todas las filas con las mismas columnas: un insert múltiple toma las claves de la primera.
        vacia = {columna.name: None for columna in fuente_sistema.columns}
        fila = [{**vacia, "id": str(uuid.uuid4()), "creado_en": momento, **dato} for dato in lista]
        with self.motor.begin() as conexion:
            conexion.execute(insert(fuente_sistema), fila)

    def actualizar_fuente(self, fuente_id: str, **valor: Any) -> None:
        with self.motor.begin() as conexion:
            conexion.execute(update(fuente_sistema).where(_F.id == fuente_id).values(**valor))

    def eliminar_fuente_sistema(self, sistema_id: str) -> None:
        with self.motor.begin() as conexion:
            conexion.execute(delete(fuente_sistema).where(_F.sistema_id == sistema_id))

    def conteo(self) -> dict[str, dict[str, dict[str, int]]]:
        """Por sistema, por tipo y por estado: cuántas fuentes hay."""
        consulta = select(_F.sistema_id, _F.tipo, _F.estado, func.count().label("cantidad")) \
            .group_by(_F.sistema_id, _F.tipo, _F.estado)
        resultado: dict[str, dict[str, dict[str, int]]] = {}
        with self.motor.connect() as conexion:
            for fila in conexion.execute(consulta):
                resultado.setdefault(fila.sistema_id, {}).setdefault(fila.tipo, {})[fila.estado] = int(fila.cantidad)
        return resultado
