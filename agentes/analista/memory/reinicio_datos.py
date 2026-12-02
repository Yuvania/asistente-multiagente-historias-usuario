"""Reinicio de los datos de prueba, una sola vez, al arrancar.

Se activa con la variable ``REINICIO_DATOS`` (cualquier texto, por ejemplo la fecha: ``2026-12-01``). Al
arrancar, si ese texto todavía no se aplicó, se borra:

- las historias y todo lo que cuelga de ellas: Repositorio de HU, solicitudes de cambio, lecciones, flujos
  guardados, avisos y documentos (también el archivo en el almacenamiento);
- el consumo del modelo y sus métricas (turnos, herramientas, confianza);
- los usuarios que no entran con Entra ID, solo si queda al menos un administrador de Entra ID activo.

Se conservan los roles, las acciones, la bitácora de seguridad, los sistemas con sus fuentes, las pruebas
automatizadas y las huellas del conocimiento (al cambiar el Repositorio, el conocimiento se recarga solo).
El texto aplicado queda guardado: reiniciar el servicio no vuelve a borrar. Para otro reinicio se usa otro texto.

Aparte, ``REINICIO_BITACORA`` (también un texto, una sola vez) vacía la bitácora de seguridad y deja una sola
entrada «Bitácora reiniciada», para que conste desde cuándo empieza de nuevo.
"""
from __future__ import annotations

import logging
import os
from typing import Any

from sqlalchemy import Column, MetaData, String, Table, delete, inspect, insert, select

from agentes.seguridad.catalogo import ROL_ADMINISTRADOR

logger = logging.getLogger(__name__)

VARIABLE = "REINICIO_DATOS"
VARIABLE_BITACORA = "REINICIO_BITACORA"
_PREFIJO_BITACORA = "bitacora:"
# Tablas que se vacían. El orden de borrado no se escribe a mano: sale de las llaves foráneas de la base
# (primero la tabla que apunta a otra; por ejemplo, leccion antes que solicitud_cambio).
LISTA_TABLA_DATO = (
    "documento_hu", "aviso", "workflow_guardado", "leccion", "solicitud_cambio", "hu_aprobada", "historia",
    "llamada_herramienta", "turno_agente", "evaluacion_confianza", "consumo_modelo",
)

_metadata = MetaData()
reinicio_aplicado = Table(
    "reinicio_datos", _metadata,
    Column("token", String(80), primary_key=True),
    Column("aplicado_en", String(40), nullable=False),
    Column("detalle", String(1000), nullable=False),
)


def _ahora() -> str:
    from datetime import UTC, datetime

    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _clave_archivo(motor, almacenamiento: Any, existente: set[str]) -> list[str]:
    """Claves de los archivos de los documentos, para borrarlos del almacenamiento después de la base."""
    if almacenamiento is None or "documento_hu" not in existente:
        return []
    tabla = Table("documento_hu", MetaData(), autoload_with=motor)
    with motor.connect() as conexion:
        return [fila.clave for fila in conexion.execute(select(tabla.c.clave)) if fila.clave]


def _borrar_archivo(almacenamiento: Any, lista_clave: list[str]) -> int:
    """Borra del almacenamiento los archivos de los documentos; si uno falla, sigue con los demás."""
    borrado = 0
    for clave in lista_clave:
        try:
            almacenamiento.borrar(clave)
            borrado += 1
        except Exception as exc:  # el archivo puede no existir; el reinicio sigue
            logger.warning("reinicio_archivo_no_borrado", extra={"event": "reinicio_archivo_no_borrado", "error": type(exc).__name__})
    return borrado


def _borrar_usuario_local(conexion, existente: set[str]) -> int:
    """Usuarios sin Entra ID, solo si queda un administrador de Entra ID activo (nunca deja la app sin dueño)."""
    if not {"usuario", "usuario_rol", "rol", "bitacora_seguridad"} <= existente:
        return 0
    from agentes.seguridad.repositorio_seguridad import EVENTO_USUARIO_BAJA, RepositorioSeguridad, rol, usuario, usuario_rol

    administrador_entra = conexion.execute(
        select(usuario.c.id).join(usuario_rol, usuario_rol.c.usuario_id == usuario.c.id)
        .join(rol, rol.c.id == usuario_rol.c.rol_id)
        .where(rol.c.nombre == ROL_ADMINISTRADOR, usuario.c.entra_oid.is_not(None), usuario.c.activo == True).limit(1)  # noqa: E712 (SQL Server no admite IS 1)
    ).first()
    if administrador_entra is None:
        logger.warning("reinicio_usuarios_conservados", extra={"event": "reinicio_usuarios_conservados",
                                                               "status": "sin_administrador_entra"})
        return 0
    lista_local = conexion.execute(select(usuario.c.id, usuario.c.nombre).where(usuario.c.entra_oid.is_(None))).all()
    for fila in lista_local:
        conexion.execute(delete(usuario_rol).where(usuario_rol.c.usuario_id == fila.id))
        conexion.execute(delete(usuario).where(usuario.c.id == fila.id))
        RepositorioSeguridad._anotar(conexion, None, EVENTO_USUARIO_BAJA, fila.nombre,
                                     "Eliminado en el reinicio de datos: no entra con Entra ID.")
    return len(lista_local)


def aplicar_reinicio(motor, *, almacenamiento: Any = None, token: str | None = None) -> dict[str, Any] | None:
    """Aplica el reinicio si ``REINICIO_DATOS`` trae un texto nuevo. Devuelve lo borrado, o None si no aplica.

    Todo lo de la base va en una sola transacción: si algo falla, no se borra nada. Los archivos del
    almacenamiento se borran solo después de que la base confirmó el borrado.
    """
    token = (token if token is not None else os.environ.get(VARIABLE, "")).strip()[:80]
    if not token:
        return None
    _metadata.create_all(motor)
    with motor.connect() as conexion:
        if conexion.execute(select(reinicio_aplicado.c.token).where(reinicio_aplicado.c.token == token)).first():
            return None
    existente = set(inspect(motor).get_table_names())
    lista_clave = _clave_archivo(motor, almacenamiento, existente)
    conteo: dict[str, int] = {}
    reflejo = MetaData()
    reflejo.reflect(bind=motor, only=[nombre for nombre in LISTA_TABLA_DATO if nombre in existente])
    with motor.begin() as conexion:
        # sorted_tables va de la tabla referida a la que la refiere: al revés, se borra primero la que apunta.
        for tabla in reversed(reflejo.sorted_tables):
            conteo[tabla.name] = conexion.execute(delete(tabla)).rowcount or 0
        conteo["usuarios_sin_entra"] = _borrar_usuario_local(conexion, existente)
        detalle = ", ".join(f"{nombre}={cantidad}" for nombre, cantidad in conteo.items())
        conexion.execute(insert(reinicio_aplicado).values(token=token, aplicado_en=_ahora(),
                                                         detalle=f"{detalle}, archivos={len(lista_clave)}"[:1000]))
    archivo = _borrar_archivo(almacenamiento, lista_clave)
    logger.warning("reinicio_datos_aplicado", extra={"event": "reinicio_datos_aplicado", "status": f"{detalle}, archivos={archivo}"})
    return {**conteo, "archivos": archivo}


def aplicar_reinicio_bitacora(motor, *, token: str | None = None) -> int | None:
    """Vacía la bitácora de seguridad si ``REINICIO_BITACORA`` trae un texto nuevo. Devuelve cuántas entradas
    borró, o None si no aplica. Deja una entrada «Bitácora reiniciada» de autor «Sistema»."""
    token = (token if token is not None else os.environ.get(VARIABLE_BITACORA, "")).strip()[:70]
    if not token:
        return None
    from agentes.seguridad.repositorio_seguridad import EVENTO_BITACORA_REINICIO, RepositorioSeguridad, bitacora_seguridad

    if "bitacora_seguridad" not in set(inspect(motor).get_table_names()):
        return None
    clave = f"{_PREFIJO_BITACORA}{token}"
    _metadata.create_all(motor)
    with motor.begin() as conexion:
        if conexion.execute(select(reinicio_aplicado.c.token).where(reinicio_aplicado.c.token == clave)).first():
            return None
        borrada = conexion.execute(delete(bitacora_seguridad)).rowcount or 0
        RepositorioSeguridad._anotar(conexion, None, EVENTO_BITACORA_REINICIO, "Bitácora de seguridad",
                                     f"Se vació la bitácora ({borrada} entradas) para empezar de nuevo.")
        conexion.execute(insert(reinicio_aplicado).values(token=clave, aplicado_en=_ahora(), detalle=f"entradas={borrada}"))
    logger.warning("reinicio_bitacora_aplicado", extra={"event": "reinicio_bitacora_aplicado", "status": f"entradas={borrada}"})
    return borrada
