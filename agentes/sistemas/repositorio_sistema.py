"""Tablas de los sistemas y de sus fuentes (glosario, reglas y mapa de módulos).

Un sistema se registra con su repositorio de código y queda activo: aparece al crear una historia de usuario.
Sus fuentes se generan solas desde el código y quedan vigentes de inmediato, sin nada que aprobar. La persona
puede editarlas, eliminarlas o agregar las suyas; la responsabilidad de revisar que estén bien es de ella.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Column, Index, Integer, MetaData, String, Table, Text, UniqueConstraint, delete, func, insert, select, update,
)
from sqlalchemy.dialects import mysql

ESTADO_SISTEMA_ACTIVO = "activo"  # aparece al crear una HU

ESTADO_FUENTE_ACTIVA = "activa"  # vigente: la ven las personas (y, en la fase 2, los agentes)
ESTADO_FUENTE_ELIMINADA = "eliminada"  # la persona la quitó: revisar el código no la vuelve a crear

ORIGEN_CODIGO = "codigo"  # generada desde el código: revisar el código la actualiza
ORIGEN_MANUAL = "manual"  # escrita o editada por una persona: revisar el código no la toca
ORIGEN_CARGA_INICIAL = "carga_inicial"  # fuentes ya revisadas del proyecto: se tratan como manuales

# Estados del flujo anterior (con aprobación). Al arrancar se pasan al flujo nuevo.
_ESTADO_ANTERIOR_ACTIVA = ("por_revisar", "aprobada", "cambio")
_ESTADO_ANTERIOR_ELIMINADA = ("descartada",)

_metadata = MetaData()
_Largo = Text().with_variant(mysql.MEDIUMTEXT(), "mysql")

sistema = Table(
    "sistema", _metadata,
    Column("id", String(36), primary_key=True),
    Column("nombre", String(120), nullable=False),
    Column("descripcion", String(500)),
    Column("repositorio_url", String(300)),
    Column("rama", String(100)),
    Column("estado", String(20), nullable=False),  # activo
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
    Column("valor", _Largo),  # valor que tenía el código en la última lectura
    Column("valor_codigo", _Largo),  # sin uso desde que no hay aprobación (se conserva por las bases existentes)
    Column("confianza", Integer, nullable=False, default=0),  # sin uso: revisar las fuentes es de la persona
    Column("estado", String(20), nullable=False),  # activa | eliminada
    Column("origen", String(20), nullable=False),  # codigo | manual | carga_inicial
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
        self._pasar_al_flujo_sin_aprobacion()

    def _pasar_al_flujo_sin_aprobacion(self) -> None:
        """Bases del flujo anterior: lo pendiente o aprobado queda vigente, lo descartado queda eliminado y todo
        sistema queda activo. Es idempotente: en una base ya convertida no cambia nada."""
        with self.motor.begin() as conexion:
            conexion.execute(update(fuente_sistema).where(_F.estado.in_(_ESTADO_ANTERIOR_ACTIVA))
                             .values(estado=ESTADO_FUENTE_ACTIVA, valor_codigo=None))
            conexion.execute(update(fuente_sistema).where(_F.estado.in_(_ESTADO_ANTERIOR_ELIMINADA))
                             .values(estado=ESTADO_FUENTE_ELIMINADA))
            conexion.execute(update(sistema).where(_S.estado != ESTADO_SISTEMA_ACTIVO)
                             .values(estado=ESTADO_SISTEMA_ACTIVO))

    # --- Sistemas ----------------------------------------------------------------------------------
    def insertar_sistema(self, datos: dict[str, Any]) -> dict[str, Any]:
        fila = {"id": str(uuid.uuid4()), "estado": ESTADO_SISTEMA_ACTIVO, "creado_en": ahora(), **datos}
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
        fila = [{**vacia, "id": str(uuid.uuid4()), "creado_en": momento, "confianza": 0,
                 "estado": ESTADO_FUENTE_ACTIVA, **dato} for dato in lista]
        with self.motor.begin() as conexion:
            conexion.execute(insert(fuente_sistema), fila)

    def actualizar_fuente(self, fuente_id: str, **valor: Any) -> None:
        with self.motor.begin() as conexion:
            conexion.execute(update(fuente_sistema).where(_F.id == fuente_id).values(**valor))

    def borrar_fuente(self, fuente_id: str) -> None:
        with self.motor.begin() as conexion:
            conexion.execute(delete(fuente_sistema).where(_F.id == fuente_id))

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
