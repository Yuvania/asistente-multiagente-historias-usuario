"""Tablas de los sistemas, de sus fuentes (glosario y reglas) y de los embeddings guardados.

Un sistema se registra con su repositorio de código y queda activo: aparece al crear una historia de usuario.
Sus fuentes se generan solas desde el código y quedan vigentes de inmediato, sin nada que aprobar. La persona
puede editarlas, eliminarlas o agregar las suyas; la responsabilidad de revisar que estén bien es de ella.
Los agentes buscan en las fuentes vigentes del sistema de la HU (``conocimiento_sistema.py``).

``vector_texto`` guarda el embedding de cada fuente y de cada HU aprobada con la huella de su texto: se
calcula una vez y solo se recalcula si el texto cambia.
"""
from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Column, Index, Integer, MetaData, String, Table, Text, UniqueConstraint, delete, func, insert, select, update,
)
from sqlalchemy.dialects import mysql

logger = logging.getLogger(__name__)

ESTADO_SISTEMA_ACTIVO = "activo"  # aparece al crear una HU

ESTADO_FUENTE_ACTIVA = "activa"  # vigente: la ven las personas y la usan los agentes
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
    # Por qué no se pudo leer el código la última vez (por ejemplo, repositorio privado sin credencial).
    # Vacío si se leyó bien. Lo ve la persona en Sistemas y aparece como alerta en Observabilidad.
    Column("aviso_codigo", String(300)),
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

vector_texto = Table(
    "vector_texto", _metadata,
    Column("clave", String(120), primary_key=True),  # «fuente:<id>» o «hu:<id>»
    Column("huella", String(64), nullable=False),  # SHA-256 del texto con el que se calculó
    Column("vector", _Largo, nullable=False),  # JSON con los números redondeados
    Column("actualizado_en", String(40), nullable=False),
)

_COLUMNA_NUEVA_SISTEMA = ("aviso_codigo",)

_S = sistema.c
_F = fuente_sistema.c
_V = vector_texto.c


def ahora() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class RepositorioSistema:
    def __init__(self, motor, *, preparar: bool = True) -> None:
        """``preparar=False``: solo lectura (los servidores MCP de los agentes no crean tablas)."""
        self.motor = motor
        if preparar:
            _metadata.create_all(motor)
            self._agregar_columna_nueva()
            self._pasar_al_flujo_sin_aprobacion()

    def _agregar_columna_nueva(self) -> None:
        """create_all no altera tablas existentes: agrega las columnas nuevas a las bases anteriores."""
        from sqlalchemy import inspect, text

        from agentes.analista.memory.sqlserver import agregar_columna_sql

        existentes = {columna["name"] for columna in inspect(self.motor).get_columns("sistema")}
        for nombre in _COLUMNA_NUEVA_SISTEMA:
            if nombre in existentes:
                continue
            tipo = sistema.c[nombre].type.compile(dialect=self.motor.dialect)
            with self.motor.begin() as conexion:
                conexion.execute(text(agregar_columna_sql(self.motor.dialect, "sistema", nombre, tipo)))
            logger.info("columna_agregada", extra={"event": "columna_agregada", "tabla": "sistema", "columna": nombre})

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

    def buscar_por_nombre(self, nombre: str) -> dict[str, Any] | None:
        """El sistema con ese nombre, sin distinguir mayúsculas (los nombres no se repiten)."""
        limpio = " ".join(str(nombre or "").split())
        if not limpio:
            return None
        with self.motor.connect() as conexion:
            fila = conexion.execute(select(sistema).where(func.lower(_S.nombre) == limpio.casefold()).limit(1)).first()
        return dict(fila._mapping) if fila else None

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

    def eliminar_sistema(self, sistema_id: str) -> None:
        """Borra el sistema, sus fuentes y los embeddings de sus fuentes, todo junto."""
        with self.motor.begin() as conexion:
            lista_id = conexion.execute(select(_F.id).where(_F.sistema_id == sistema_id)).scalars().all()
            for inicio in range(0, len(lista_id), 500):
                parte = [f"fuente:{fuente_id}" for fuente_id in lista_id[inicio:inicio + 500]]
                conexion.execute(delete(vector_texto).where(_V.clave.in_(parte)))
            conexion.execute(delete(fuente_sistema).where(_F.sistema_id == sistema_id))
            conexion.execute(delete(sistema).where(sistema.c.id == sistema_id))

    def fuente_vigente(self, sistema_id: str, lista_tipo: tuple[str, ...]) -> list[dict[str, Any]]:
        """Lo que usan los agentes: las fuentes activas del sistema (generadas y manuales), nunca las eliminadas."""
        consulta = select(_F.id, _F.tipo, _F.titulo, _F.texto, _F.valor, _F.origen).where(
            _F.sistema_id == sistema_id, _F.estado == ESTADO_FUENTE_ACTIVA, _F.tipo.in_(lista_tipo),
        ).order_by(_F.tipo, _F.clave)
        with self.motor.connect() as conexion:
            return [dict(fila._mapping) for fila in conexion.execute(consulta)]

    # --- Embeddings guardados ----------------------------------------------------------------------
    def leer_vector(self, lista_clave: list[str]) -> dict[str, tuple[str, str]]:
        """{clave: (huella, vector JSON)} de las claves que ya tienen embedding."""
        resultado: dict[str, tuple[str, str]] = {}
        with self.motor.connect() as conexion:
            for inicio in range(0, len(lista_clave), 500):
                parte = lista_clave[inicio:inicio + 500]
                for fila in conexion.execute(select(_V.clave, _V.huella, _V.vector).where(_V.clave.in_(parte))):
                    resultado[fila.clave] = (fila.huella, fila.vector)
        return resultado

    def guardar_vector(self, lista: list[tuple[str, str, str]]) -> None:
        """Guarda (clave, huella, vector JSON); reemplaza el anterior de la misma clave."""
        if not lista:
            return
        momento = ahora()
        with self.motor.begin() as conexion:
            conexion.execute(delete(vector_texto).where(_V.clave.in_([clave for clave, _, _ in lista])))
            conexion.execute(insert(vector_texto), [
                {"clave": clave, "huella": huella, "vector": vector, "actualizado_en": momento}
                for clave, huella, vector in lista])

    def conteo(self) -> dict[str, dict[str, dict[str, int]]]:
        """Por sistema, por tipo y por estado: cuántas fuentes hay."""
        consulta = select(_F.sistema_id, _F.tipo, _F.estado, func.count().label("cantidad")) \
            .group_by(_F.sistema_id, _F.tipo, _F.estado)
        resultado: dict[str, dict[str, dict[str, int]]] = {}
        with self.motor.connect() as conexion:
            for fila in conexion.execute(consulta):
                resultado.setdefault(fila.sistema_id, {}).setdefault(fila.tipo, {})[fila.estado] = int(fila.cantidad)
        return resultado
