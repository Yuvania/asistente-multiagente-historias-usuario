"""Usuarios, roles y la asignación de roles a usuarios y de acciones a roles (misma base del Repositorio de HU).

Las acciones no tienen tabla propia: viven en el catálogo del código (``catalogo.py``) y aquí solo se
guarda qué rol tiene cada código. Un código que se retire del catálogo deja de contar sin migraciones.
"""
from __future__ import annotations

import logging
import re
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Boolean, Column, ForeignKey, Index, Integer, MetaData, String, Table, delete, insert, inspect, select, text, update,
)
from sqlalchemy.exc import IntegrityError

from agentes.analista.memory.sqlserver import agregar_columna_sql, indice_unico_opcional_sql
from agentes.seguridad.catalogo import ACCION, CODIGO_ACCION, LISTA_ROL_INICIAL, ROL_ADMINISTRADOR, accion_de
from agentes.seguridad.clave import cifrar_clave, verificar_clave

logger = logging.getLogger(__name__)

_GUID = String(36)
_metadata = MetaData()
usuario = Table(
    "usuario", _metadata,
    Column("id", _GUID, primary_key=True),
    Column("usuario", String(60), nullable=False, unique=True),
    Column("nombre", String(120), nullable=False),
    Column("clave", String(200), nullable=False),
    Column("activo", Boolean, nullable=False, default=True),
    Column("creado_en", String(40), nullable=False),
    # Inicio de sesión con Microsoft: el Id. de objeto de la persona en Entra ID (vacío en usuarios locales).
    Column("entra_oid", String(36)),
    # Sube al cerrar sesión o cambiar la contraseña: invalida los tokens emitidos antes.
    Column("version_sesion", Integer, nullable=False, default=0, server_default="0"),
    # Único pero opcional: en SQL Server el índice excluye los vacíos (solo admite un NULL en un índice único).
    Index("ux_usuario_entra_oid", "entra_oid", unique=True, mssql_where=text("entra_oid IS NOT NULL")),
)
# Bitácora de seguridad: quién cambió qué en usuarios, roles y acciones (no se edita ni se borra desde la aplicación).
# No tiene pantalla: se conserva para la auditoría que se montará más adelante.
bitacora_seguridad = Table(
    "bitacora_seguridad", _metadata,
    Column("id", _GUID, primary_key=True),
    Column("fecha", String(40), nullable=False),
    Column("autor_id", _GUID),
    Column("autor", String(120), nullable=False),
    Column("evento", String(40), nullable=False),
    Column("objetivo", String(160), nullable=False),
    Column("detalle", String(2000), nullable=False, default=""),
    Index("ix_bitacora_seguridad_fecha", "fecha"),
)
# Columnas agregadas después de crear la tabla (create_all no altera tablas existentes).
_COLUMNA_NUEVA = {"usuario": ("entra_oid", "version_sesion"), "rol": ("activo",)}
rol = Table(
    "rol", _metadata,
    Column("id", _GUID, primary_key=True),
    Column("nombre", String(80), nullable=False, unique=True),
    Column("descripcion", String(300), nullable=False, default=""),
    Column("creado_en", String(40), nullable=False),
    # Un rol inactivo no da acciones a nadie, pero conserva sus acciones y sus usuarios para volver a activarlo.
    Column("activo", Boolean, nullable=False, default=True, server_default=text("1")),
)
usuario_rol = Table(
    "usuario_rol", _metadata,
    Column("usuario_id", _GUID, ForeignKey("usuario.id", name="fk_usuario_rol_usuario"), primary_key=True),
    Column("rol_id", _GUID, ForeignKey("rol.id", name="fk_usuario_rol_rol"), primary_key=True),
)
rol_accion = Table(
    "rol_accion", _metadata,
    Column("rol_id", _GUID, ForeignKey("rol.id", name="fk_rol_accion_rol"), primary_key=True),
    Column("accion", String(80), primary_key=True),
    Index("ix_rol_accion_accion", "accion"),
)

EVENTO_USUARIO_ALTA = "usuario_alta"
EVENTO_USUARIO_ROLES = "usuario_roles"
EVENTO_USUARIO_ESTADO = "usuario_estado"
EVENTO_USUARIO_CLAVE = "usuario_clave"
EVENTO_USUARIO_NOMBRE = "usuario_nombre"
EVENTO_USUARIO_BAJA = "usuario_baja"
EVENTO_BITACORA_REINICIO = "bitacora_reiniciada"
EVENTO_ROL_ALTA = "rol_alta"
EVENTO_ROL_CAMBIO = "rol_cambio"
EVENTO_ROL_BAJA = "rol_baja"

_PATRON_USUARIO = re.compile(r"^[a-zA-Z0-9._-]{3,60}$")
_LARGO_MINIMO_CLAVE = 8


class SeguridadError(Exception):
    def __init__(self, mensaje: str, *, no_encontrado: bool = False) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.no_encontrado = no_encontrado


def _ahora() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _nombre_accion(lista_codigo) -> set[str]:
    return {accion_de(codigo).nombre for codigo in (lista_codigo or []) if codigo in CODIGO_ACCION}


def _diferencia(titulo: str, antes: set[str], despues: set[str]) -> str:
    """«Roles: + Product Owner; − Consulta.» o vacío si no cambió nada."""
    agregado, quitado = sorted(despues - antes), sorted(antes - despues)
    partes = ([f"+ {', '.join(agregado)}"] if agregado else []) + ([f"− {', '.join(quitado)}"] if quitado else [])
    return f"{titulo}: {'; '.join(partes)}." if partes else ""


def _validar_clave(clave: str) -> None:
    if len(clave or "") < _LARGO_MINIMO_CLAVE:
        raise SeguridadError(f"La contraseña debe tener al menos {_LARGO_MINIMO_CLAVE} caracteres.")


class RepositorioSeguridad:
    def __init__(self, motor) -> None:
        self.motor = motor
        _metadata.create_all(motor)
        self._agregar_columnas_nuevas()

    def _agregar_columnas_nuevas(self) -> None:
        inspector = inspect(self.motor)
        for nombre_tabla, lista_columna in _COLUMNA_NUEVA.items():
            existentes = {columna["name"] for columna in inspector.get_columns(nombre_tabla)}
            tabla = _metadata.tables[nombre_tabla]
            for nombre_columna in lista_columna:
                if nombre_columna in existentes:
                    continue
                columna = tabla.c[nombre_columna]
                tipo = columna.type.compile(dialect=self.motor.dialect)
                defecto = f" DEFAULT {columna.server_default.arg}" if columna.server_default is not None else ""
                nulo = " NOT NULL" if not columna.nullable else ""
                with self.motor.begin() as conexion:
                    conexion.execute(text(agregar_columna_sql(
                        self.motor.dialect, nombre_tabla, nombre_columna, f"{tipo}{defecto}{nulo}")))
                    if columna.name == "entra_oid":
                        conexion.execute(text(indice_unico_opcional_sql(
                            self.motor.dialect, "ux_usuario_entra_oid", "usuario", "entra_oid")))
                logger.info("columna_agregada", extra={"event": "columna_agregada", "tabla": nombre_tabla,
                                                        "columna": nombre_columna})

    # --- Arranque -----------------------------------------------------
    def inicializar(self, administrador_usuario: str | None = None, administrador_clave: str | None = None) -> None:
        """Base nueva: crea los roles iniciales y, con usuario y clave, el administrador local (con Entra no se pasan:
        el primero sale de ENTRA_ADMIN_INICIAL_OID). Siempre agrega al Administrador las acciones nuevas del catálogo,
        para que nunca quede sin poder asignarlas."""
        with self.motor.begin() as conexion:
            if conexion.execute(select(rol.c.id).limit(1)).first() is None:
                for nombre, descripcion, lista_codigo in LISTA_ROL_INICIAL:
                    rol_id = str(uuid.uuid4())
                    conexion.execute(insert(rol).values(id=rol_id, nombre=nombre, descripcion=descripcion, creado_en=_ahora()))
                    for codigo in lista_codigo:
                        conexion.execute(insert(rol_accion).values(rol_id=rol_id, accion=codigo))
                logger.info("roles_iniciales_creados", extra={"event": "roles_iniciales_creados"})
            administrador_id = conexion.execute(select(rol.c.id).where(rol.c.nombre == ROL_ADMINISTRADOR)).scalar()
            if administrador_id:
                actuales = set(conexion.execute(select(rol_accion.c.accion).where(rol_accion.c.rol_id == administrador_id)).scalars())
                for codigo in sorted(CODIGO_ACCION - actuales):
                    conexion.execute(insert(rol_accion).values(rol_id=administrador_id, accion=codigo))
            if (administrador_usuario and administrador_clave and administrador_id
                    and conexion.execute(select(usuario.c.id).limit(1)).first() is None):
                usuario_id = str(uuid.uuid4())
                conexion.execute(insert(usuario).values(
                    id=usuario_id, usuario=administrador_usuario, nombre="Administrador",
                    clave=cifrar_clave(administrador_clave), activo=True, creado_en=_ahora()))
                conexion.execute(insert(usuario_rol).values(usuario_id=usuario_id, rol_id=administrador_id))
                self._anotar(conexion, None, EVENTO_USUARIO_ALTA, "Administrador",
                             "Administrador inicial (ACCESO_USUARIO), con el rol Administrador.")
                logger.info("administrador_inicial_creado", extra={"event": "administrador_inicial_creado"})

    # --- Sesión -------------------------------------------------------
    def autenticar(self, nombre_usuario: str, clave: str) -> dict[str, Any] | None:
        with self.motor.connect() as conexion:
            fila = conexion.execute(select(usuario).where(usuario.c.usuario == (nombre_usuario or "").strip())).first()
        if fila is None or not fila.activo or not verificar_clave(clave or "", fila.clave):
            return None
        return self.obtener_usuario(fila.id)

    def obtener_usuario(self, usuario_id: str) -> dict[str, Any] | None:
        with self.motor.connect() as conexion:
            fila = conexion.execute(select(usuario).where(usuario.c.id == usuario_id)).first()
            if fila is None:
                return None
            lista_rol = conexion.execute(
                select(rol.c.id, rol.c.nombre).join(usuario_rol, usuario_rol.c.rol_id == rol.c.id)
                .where(usuario_rol.c.usuario_id == usuario_id).order_by(rol.c.nombre)).all()
            lista_accion = conexion.execute(
                select(rol_accion.c.accion).distinct().join(usuario_rol, usuario_rol.c.rol_id == rol_accion.c.rol_id)
                .join(rol, rol.c.id == rol_accion.c.rol_id)
                .where(usuario_rol.c.usuario_id == usuario_id, rol.c.activo == True)).scalars().all()  # noqa: E712
        return {
            "id": fila.id, "usuario": fila.usuario, "nombre": fila.nombre, "activo": bool(fila.activo),
            "roles": [{"id": r.id, "nombre": r.nombre} for r in lista_rol],
            "acciones": sorted(set(lista_accion) & CODIGO_ACCION),
            "origen": "entra" if fila.entra_oid else "local",
        }

    def version_sesion(self, usuario_id: str) -> int | None:
        with self.motor.connect() as conexion:
            valor = conexion.execute(select(usuario.c.version_sesion).where(usuario.c.id == usuario_id)).scalar()
        return None if valor is None else int(valor)

    def cerrar_sesiones(self, usuario_id: str) -> None:
        """Invalida todos los tokens emitidos a la persona (cerrar sesión, cambio de contraseña)."""
        with self.motor.begin() as conexion:
            conexion.execute(update(usuario).where(usuario.c.id == usuario_id)
                             .values(version_sesion=usuario.c.version_sesion + 1))

    # --- Bitácora de seguridad ---------------------------------------
    @staticmethod
    def _anotar(conexion, autor: dict[str, Any] | None, evento: str, objetivo: str, detalle: str) -> None:
        conexion.execute(insert(bitacora_seguridad).values(
            id=str(uuid.uuid4()), fecha=_ahora(), autor_id=(autor or {}).get("id"),
            autor=((autor or {}).get("nombre") or "Sistema")[:120], evento=evento[:40],
            objetivo=(objetivo or "")[:160], detalle=(detalle or "")[:2000]))

    def anotar(self, autor: dict[str, Any] | None, evento: str, objetivo: str, detalle: str) -> None:
        with self.motor.begin() as conexion:
            self._anotar(conexion, autor, evento, objetivo, detalle)

    def listar_bitacora(self, limite: int = 300) -> list[dict[str, Any]]:
        consulta = select(bitacora_seguridad).order_by(bitacora_seguridad.c.fecha.desc()).limit(limite)
        with self.motor.connect() as conexion:
            return [dict(fila._mapping) for fila in conexion.execute(consulta)]

    # --- Microsoft Entra ID -------------------------------------------
    def ingresar_con_entra(self, *, oid: str, usuario_entra: str, nombre: str,
                           es_administrador_inicial: bool) -> dict[str, Any]:
        """La persona que Entra ID ya autenticó. La primera vez se da de alta sin roles (alguien con permiso se
        los asigna en Seguridad › Usuarios); la del administrador inicial recibe el rol Administrador."""
        with self.motor.begin() as conexion:
            fila = conexion.execute(select(usuario).where(usuario.c.entra_oid == oid)).first()
            if fila is None:
                usuario_id = str(uuid.uuid4())
                nombre_final = (nombre or usuario_entra or "Persona sin nombre").strip()[:120]
                conexion.execute(insert(usuario).values(
                    id=usuario_id, usuario=self._usuario_libre(conexion, usuario_entra or oid),
                    nombre=nombre_final, clave="", activo=True,
                    creado_en=_ahora(), entra_oid=oid, version_sesion=0))
                self._anotar(conexion, None, EVENTO_USUARIO_ALTA, nombre_final,
                             "Primer ingreso con Microsoft; queda sin roles hasta que se los asignen.")
                logger.info("usuario_entra_creado", extra={"event": "usuario_entra_creado"})
            else:
                usuario_id = fila.id
                if nombre and nombre.strip() and nombre.strip()[:120] != fila.nombre:
                    conexion.execute(update(usuario).where(usuario.c.id == usuario_id).values(nombre=nombre.strip()[:120]))
            if es_administrador_inicial:
                tiene_rol = conexion.execute(select(usuario_rol.c.rol_id).where(usuario_rol.c.usuario_id == usuario_id)).first()
                administrador_id = conexion.execute(select(rol.c.id).where(rol.c.nombre == ROL_ADMINISTRADOR)).scalar()
                if tiene_rol is None and administrador_id:
                    conexion.execute(insert(usuario_rol).values(usuario_id=usuario_id, rol_id=administrador_id))
                    self._anotar(conexion, None, EVENTO_USUARIO_ROLES, nombre or usuario_entra,
                                 f"Rol {ROL_ADMINISTRADOR} por ser el administrador inicial (ENTRA_ADMIN_INICIAL_OID).")
                    logger.info("administrador_inicial_entra", extra={"event": "administrador_inicial_entra"})
        return self.obtener_usuario(usuario_id)

    @staticmethod
    def _usuario_libre(conexion, base: str) -> str:
        """El nombre de usuario es único: si ya existe (por ejemplo, un usuario local), se le agrega un número."""
        base = (base or "persona").strip().lower()[:56]
        candidato, numero = base, 1
        while conexion.execute(select(usuario.c.id).where(usuario.c.usuario == candidato)).first() is not None:
            numero += 1
            candidato = f"{base}-{numero}"
        return candidato

    # --- Usuarios -----------------------------------------------------
    def listar_usuario(self, busqueda: str = "") -> list[dict[str, Any]]:
        consulta = select(usuario.c.id).order_by(usuario.c.nombre)
        texto = (busqueda or "").strip()
        if texto:
            patron = f"%{texto}%"
            consulta = consulta.where(usuario.c.nombre.ilike(patron) | usuario.c.usuario.ilike(patron))
        with self.motor.connect() as conexion:
            lista_id = conexion.execute(consulta).scalars().all()
        return [self.obtener_usuario(usuario_id) for usuario_id in lista_id]

    def crear_usuario(self, nombre_usuario: str, nombre: str, clave: str, lista_rol_id: list[str], *,
                      autor: dict[str, Any] | None = None) -> dict[str, Any]:
        nombre_usuario = (nombre_usuario or "").strip()
        if not _PATRON_USUARIO.match(nombre_usuario):
            raise SeguridadError("El usuario debe tener de 3 a 60 caracteres: letras, números, punto, guion o guion bajo.")
        if not (nombre or "").strip():
            raise SeguridadError("Escriba el nombre de la persona.")
        _validar_clave(clave)
        usuario_id = str(uuid.uuid4())
        try:
            with self.motor.begin() as conexion:
                conexion.execute(insert(usuario).values(
                    id=usuario_id, usuario=nombre_usuario, nombre=nombre.strip()[:120], clave=cifrar_clave(clave),
                    activo=True, creado_en=_ahora()))
                self._reemplazar_rol(conexion, usuario_id, lista_rol_id)
                roles = self._nombres_rol(conexion, lista_rol_id)
                self._anotar(conexion, autor, EVENTO_USUARIO_ALTA, nombre.strip()[:120],
                             f"Usuario «{nombre_usuario}» con roles: {roles or 'ninguno'}.")
        except IntegrityError as exc:
            raise SeguridadError("Ya existe un usuario con ese nombre de usuario.") from exc
        return self.obtener_usuario(usuario_id)

    def actualizar_usuario(
        self, usuario_id: str, *, nombre: str | None = None, activo: bool | None = None,
        clave: str | None = None, lista_rol_id: list[str] | None = None, autor: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        antes = self.obtener_usuario(usuario_id)
        if antes is None:
            raise SeguridadError("El usuario no existe.", no_encontrado=True)
        valores: dict[str, Any] = {}
        if nombre is not None:
            if not nombre.strip():
                raise SeguridadError("Escriba el nombre de la persona.")
            valores["nombre"] = nombre.strip()[:120]
        if activo is not None:
            valores["activo"] = activo
        if clave:
            _validar_clave(clave)
            valores["clave"] = cifrar_clave(clave)
            # Con la contraseña nueva, las sesiones abiertas con la anterior dejan de valer.
            valores["version_sesion"] = usuario.c.version_sesion + 1
        with self.motor.begin() as conexion:
            if valores:
                conexion.execute(update(usuario).where(usuario.c.id == usuario_id).values(**valores))
            if lista_rol_id is not None:
                self._reemplazar_rol(conexion, usuario_id, lista_rol_id)
            self._exigir_administrador(conexion)
            self._anotar_cambio_usuario(conexion, autor, antes, nombre=valores.get("nombre"), activo=activo,
                                        clave=bool(clave), lista_rol_id=lista_rol_id)
        return self.obtener_usuario(usuario_id)

    def _anotar_cambio_usuario(self, conexion, autor, antes: dict[str, Any], *, nombre: str | None,
                               activo: bool | None, clave: bool, lista_rol_id: list[str] | None) -> None:
        objetivo = antes["nombre"]
        if nombre is not None and nombre != antes["nombre"]:
            self._anotar(conexion, autor, EVENTO_USUARIO_NOMBRE, objetivo, f"Nombre: «{antes['nombre']}» → «{nombre}».")
        if activo is not None and activo != antes["activo"]:
            self._anotar(conexion, autor, EVENTO_USUARIO_ESTADO, objetivo, "Activado." if activo else "Desactivado.")
        if clave:
            self._anotar(conexion, autor, EVENTO_USUARIO_CLAVE, objetivo,
                         "Contraseña cambiada; se cerraron sus sesiones abiertas.")
        if lista_rol_id is not None:
            previos = {rol["nombre"] for rol in antes["roles"]}
            nuevos = set(self._nombres_rol(conexion, lista_rol_id).split(", ")) - {""}
            detalle = _diferencia("Roles", previos, nuevos)
            if detalle:
                self._anotar(conexion, autor, EVENTO_USUARIO_ROLES, objetivo, detalle)

    @staticmethod
    def _nombres_rol(conexion, lista_rol_id: list[str] | None) -> str:
        if not lista_rol_id:
            return ""
        nombres = conexion.execute(select(rol.c.nombre).where(rol.c.id.in_(list(lista_rol_id)))).scalars().all()
        return ", ".join(sorted(nombres))

    def _reemplazar_rol(self, conexion, usuario_id: str, lista_rol_id: list[str]) -> None:
        validos = set(conexion.execute(select(rol.c.id).where(rol.c.id.in_(list(lista_rol_id or [])))).scalars())
        if len(validos) != len(set(lista_rol_id or [])):
            raise SeguridadError("Alguno de los roles no existe.")
        conexion.execute(delete(usuario_rol).where(usuario_rol.c.usuario_id == usuario_id))
        for rol_id in sorted(validos):
            conexion.execute(insert(usuario_rol).values(usuario_id=usuario_id, rol_id=rol_id))

    def _exigir_administrador(self, conexion) -> None:
        """Siempre debe quedar al menos una persona activa que pueda asignar roles y acciones."""
        consulta = (
            select(usuario.c.id).join(usuario_rol, usuario_rol.c.usuario_id == usuario.c.id)
            .join(rol_accion, rol_accion.c.rol_id == usuario_rol.c.rol_id)
            .join(rol, rol.c.id == usuario_rol.c.rol_id)
            .where(usuario.c.activo == True, rol.c.activo == True,  # noqa: E712
                   rol_accion.c.accion == ACCION.ROL_ADMINISTRAR).limit(1)  # noqa: E712 (SQL Server no admite IS 1)
        )
        if conexion.execute(consulta).first() is None:
            raise SeguridadError("El cambio dejaría el sistema sin nadie que pueda administrar roles. No se aplicó.")

    # --- Roles --------------------------------------------------------
    def listar_rol(self) -> list[dict[str, Any]]:
        with self.motor.connect() as conexion:
            lista_fila = conexion.execute(select(rol).order_by(rol.c.nombre)).all()
            lista_asignacion = conexion.execute(select(rol_accion)).all()
            lista_conteo = conexion.execute(select(usuario_rol.c.rol_id)).scalars().all()
        acciones_por_rol: dict[str, list[str]] = {}
        for fila in lista_asignacion:
            if fila.accion in CODIGO_ACCION:
                acciones_por_rol.setdefault(fila.rol_id, []).append(fila.accion)
        return [{
            "id": fila.id, "nombre": fila.nombre, "descripcion": fila.descripcion or "",
            "activo": bool(fila.activo), "creado_en": fila.creado_en,
            "acciones": sorted(acciones_por_rol.get(fila.id, [])),
            "usuarios": lista_conteo.count(fila.id),
        } for fila in lista_fila]

    def _obtener_rol(self, rol_id: str) -> dict[str, Any]:
        encontrado = next((item for item in self.listar_rol() if item["id"] == rol_id), None)
        if encontrado is None:
            raise SeguridadError("El rol no existe.", no_encontrado=True)
        return encontrado

    def crear_rol(self, nombre: str, descripcion: str, lista_accion: list[str], *,
                  autor: dict[str, Any] | None = None) -> dict[str, Any]:
        if not (nombre or "").strip():
            raise SeguridadError("Escriba el nombre del rol.")
        rol_id = str(uuid.uuid4())
        try:
            with self.motor.begin() as conexion:
                conexion.execute(insert(rol).values(
                    id=rol_id, nombre=nombre.strip()[:80], descripcion=(descripcion or "").strip()[:300], creado_en=_ahora()))
                self._reemplazar_accion(conexion, rol_id, lista_accion)
                self._anotar(conexion, autor, EVENTO_ROL_ALTA, nombre.strip()[:80],
                             "Acciones: " + (", ".join(sorted(_nombre_accion(lista_accion))) or "ninguna") + ".")
        except IntegrityError as exc:
            raise SeguridadError("Ya existe un rol con ese nombre.") from exc
        return self._obtener_rol(rol_id)

    def actualizar_rol(
        self, rol_id: str, *, nombre: str | None = None, descripcion: str | None = None,
        lista_accion: list[str] | None = None, activo: bool | None = None, autor: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        antes = self._obtener_rol(rol_id)
        valores: dict[str, Any] = {}
        if activo is not None and activo != antes["activo"]:
            if not activo and antes["nombre"] == ROL_ADMINISTRADOR:
                raise SeguridadError("El rol Administrador no se puede inactivar.")
            valores["activo"] = bool(activo)
        if nombre is not None:
            if not nombre.strip():
                raise SeguridadError("Escriba el nombre del rol.")
            # Las protecciones del rol Administrador (no se inactiva ni se elimina) van por su nombre.
            if antes["nombre"] == ROL_ADMINISTRADOR and nombre.strip() != ROL_ADMINISTRADOR:
                raise SeguridadError("El rol Administrador no se puede renombrar.")
            valores["nombre"] = nombre.strip()[:80]
        if descripcion is not None:
            valores["descripcion"] = descripcion.strip()[:300]
        try:
            with self.motor.begin() as conexion:
                if valores:
                    conexion.execute(update(rol).where(rol.c.id == rol_id).values(**valores))
                if lista_accion is not None:
                    self._reemplazar_accion(conexion, rol_id, lista_accion)
                self._exigir_administrador(conexion)
                cambio = []
                if "nombre" in valores and valores["nombre"] != antes["nombre"]:
                    cambio.append(f"Nombre: «{antes['nombre']}» → «{valores['nombre']}».")
                if "descripcion" in valores and valores["descripcion"] != antes["descripcion"]:
                    cambio.append("Descripción cambiada.")
                if "activo" in valores:
                    cambio.append("Rol activado." if valores["activo"] else "Rol inactivado.")
                if lista_accion is not None:
                    cambio.append(_diferencia("Acciones", _nombre_accion(antes["acciones"]), _nombre_accion(lista_accion)))
                detalle = " ".join(item for item in cambio if item)
                if detalle:
                    self._anotar(conexion, autor, EVENTO_ROL_CAMBIO, valores.get("nombre") or antes["nombre"], detalle)
        except IntegrityError as exc:
            raise SeguridadError("Ya existe un rol con ese nombre.") from exc
        return self._obtener_rol(rol_id)

    def eliminar_rol(self, rol_id: str, *, autor: dict[str, Any] | None = None) -> None:
        antes = self._obtener_rol(rol_id)
        with self.motor.begin() as conexion:
            conexion.execute(delete(usuario_rol).where(usuario_rol.c.rol_id == rol_id))
            conexion.execute(delete(rol_accion).where(rol_accion.c.rol_id == rol_id))
            conexion.execute(delete(rol).where(rol.c.id == rol_id))
            self._exigir_administrador(conexion)
            self._anotar(conexion, autor, EVENTO_ROL_BAJA, antes["nombre"],
                         f"Rol eliminado; lo tenían {antes['usuarios']} persona(s).")

    def _reemplazar_accion(self, conexion, rol_id: str, lista_accion: list[str]) -> None:
        desconocida = set(lista_accion or []) - CODIGO_ACCION
        if desconocida:
            raise SeguridadError("Alguna de las acciones no existe en el catálogo.")
        conexion.execute(delete(rol_accion).where(rol_accion.c.rol_id == rol_id))
        for codigo in sorted(set(lista_accion or [])):
            conexion.execute(insert(rol_accion).values(rol_id=rol_id, accion=codigo))
