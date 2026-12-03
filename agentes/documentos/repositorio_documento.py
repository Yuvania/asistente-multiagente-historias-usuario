"""Tabla de los documentos de cada HU: qué archivo es, de qué HU, quién lo subió y, si se eliminó, quién y cuándo.

El archivo vive en el almacenamiento (clave); aquí solo sus datos. Un documento eliminado no se borra de la
tabla: queda la marca de quién lo eliminó y cuándo, para la auditoría.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Column, Index, Integer, MetaData, String, Table, Text, case, func, insert, select, update
from sqlalchemy.dialects import mysql

TIPO_FIRMADA = "firmada"
TIPO_ADENDA = "adenda"
TIPO_OTRO = "otro"
LISTA_TIPO = (TIPO_FIRMADA, TIPO_ADENDA, TIPO_OTRO)
RESUMEN_VACIO = {"firmada": False, "firmada_en": None, "adendas": 0, "otros": 0}

_metadata = MetaData()
_Largo = Text().with_variant(mysql.MEDIUMTEXT(), "mysql")

documento_hu = Table(
    "documento_hu", _metadata,
    Column("id", String(36), primary_key=True),
    Column("historia_id", String(36), nullable=False),
    Column("tipo", String(20), nullable=False),  # firmada | adenda | otro
    Column("revision", Integer, nullable=False),  # revisión de la HU a la que corresponde
    Column("nombre", String(160), nullable=False),  # nombre original, ya limpio
    Column("extension", String(10), nullable=False),
    Column("tipo_contenido", String(120), nullable=False),
    Column("tamano", Integer, nullable=False),
    Column("sha256", String(64), nullable=False),
    Column("clave", String(300), nullable=False),  # dónde está en el almacenamiento
    Column("motivo", _Largo),  # adenda: qué cambia; otro: su descripción (opcional)
    Column("leccion_id", String(36)),  # adenda: la lección aprendida que se registró con ella
    Column("leccion", _Largo),  # adenda: el texto de esa lección, para mostrarlo junto al documento
    Column("subido_por", String(120)),
    Column("subido_por_usuario", String(60)),
    Column("subido_en", String(40), nullable=False),
    Column("eliminado_por", String(120)),
    Column("eliminado_en", String(40)),
    Index("ix_documento_hu_historia", "historia_id"),
)

_D = documento_hu.c


def _ahora() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class RepositorioDocumento:
    def __init__(self, motor) -> None:
        self.motor = motor
        _metadata.create_all(motor)

    def nuevo_id(self) -> str:
        return str(uuid.uuid4())

    def insertar(self, datos: dict[str, Any]) -> dict[str, Any]:
        fila = {**datos, "subido_en": datos.get("subido_en") or _ahora()}
        with self.motor.begin() as conexion:
            conexion.execute(insert(documento_hu).values(**fila))
        return self.obtener(fila["id"])

    def obtener(self, documento_id: str) -> dict[str, Any] | None:
        with self.motor.connect() as conexion:
            fila = conexion.execute(select(documento_hu).where(_D.id == documento_id)).first()
        return dict(fila._mapping) if fila else None

    def listar(self, historia_id: str) -> list[dict[str, Any]]:
        """Los documentos vigentes de la HU: la firmada, las adendas y los otros, de los más antiguos a los más nuevos."""
        orden_tipo = case((_D.tipo == TIPO_FIRMADA, 0), (_D.tipo == TIPO_ADENDA, 1), else_=2)
        consulta = select(documento_hu).where(_D.historia_id == historia_id, _D.eliminado_en.is_(None)) \
            .order_by(orden_tipo, _D.subido_en)
        with self.motor.connect() as conexion:
            return [dict(fila._mapping) for fila in conexion.execute(consulta)]

    def hay_igual(self, historia_id: str, sha256: str) -> bool:
        consulta = select(_D.id).where(_D.historia_id == historia_id, _D.sha256 == sha256, _D.eliminado_en.is_(None)).limit(1)
        with self.motor.connect() as conexion:
            return conexion.execute(consulta).first() is not None

    def marcar_eliminado(self, documento_id: str, *, por: str | None) -> None:
        with self.motor.begin() as conexion:
            conexion.execute(update(documento_hu).where(_D.id == documento_id, _D.eliminado_en.is_(None))
                             .values(eliminado_por=(por or None) and por[:120], eliminado_en=_ahora()))

    def resumen(self, historia_id: str | None = None) -> dict[str, dict[str, Any]]:
        """Por HU: si está firmada (y cuándo), cuántas adendas y cuántos otros documentos tiene. Solo los vigentes."""
        # sum(case) y min(case) en lugar de FILTER: TiDB/MySQL no lo soportan.
        es_firmada = _D.tipo == TIPO_FIRMADA
        consulta = select(
            _D.historia_id,
            func.sum(case((es_firmada, 1), else_=0)).label("firmadas"),
            func.min(case((es_firmada, _D.subido_en), else_=None)).label("firmada_en"),
            func.sum(case((_D.tipo == TIPO_ADENDA, 1), else_=0)).label("adendas"),
            func.sum(case((_D.tipo == TIPO_OTRO, 1), else_=0)).label("otros"),
        ).where(_D.eliminado_en.is_(None)).group_by(_D.historia_id)
        if historia_id:
            consulta = consulta.where(_D.historia_id == historia_id)
        with self.motor.connect() as conexion:
            filas = conexion.execute(consulta).all()
        return {
            fila.historia_id: {
                "firmada": int(fila.firmadas or 0) > 0,
                "firmada_en": fila.firmada_en,
                "adendas": int(fila.adendas or 0),
                "otros": int(fila.otros or 0),
            }
            for fila in filas
        }
