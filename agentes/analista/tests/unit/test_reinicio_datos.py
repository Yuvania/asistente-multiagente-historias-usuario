"""Reinicio de los datos de prueba: borra historias, consumo y usuarios sin Entra ID una sola vez por texto."""
from __future__ import annotations

import pytest
from sqlalchemy import MetaData, Table, func, select, update

from agentes.analista.memory.reinicio_datos import aplicar_reinicio
from agentes.analista.memory.repositorio import RepositorioHU
from agentes.documentos.repositorio_documento import RepositorioDocumento
from agentes.metricas.repositorio_consumo import RepositorioConsumo
from agentes.seguridad.repositorio_seguridad import RepositorioSeguridad, bitacora_seguridad, rol, usuario
from agentes.sistemas.repositorio_sistema import RepositorioSistema
from agentes.sistemas.sistema_service import SistemaService


class _Almacen:
    def __init__(self):
        self.borrado = []

    def borrar(self, clave):
        self.borrado.append(clave)


def _cantidad(motor, nombre):
    tabla = Table(nombre, MetaData(), autoload_with=motor)
    with motor.connect() as conexion:
        return conexion.execute(select(func.count()).select_from(tabla)).scalar()


def _base(tmp_path, *, con_admin_entra=True):
    repositorio = RepositorioHU(tmp_path / "reinicio.db")
    motor = repositorio.motor
    RepositorioConsumo(motor)
    documentos = RepositorioDocumento(motor)
    seguridad = RepositorioSeguridad(motor)
    seguridad.inicializar("admin", "clave-inicial-1")  # usuario local
    administrador = next(r for r in seguridad.listar_rol() if r["nombre"] == "Administrador")
    entra = seguridad.crear_usuario("persona.entra", "Persona Entra", "clave-segura-1", [administrador["id"]])
    if con_admin_entra:
        with motor.begin() as conexion:
            conexion.execute(update(usuario).where(usuario.c.id == entra["id"]).values(entra_oid="oid-1"))
    SistemaService(RepositorioSistema(motor)).sembrar_matricula()
    documentos.insertar({"id": documentos.nuevo_id(), "historia_id": "h-1", "tipo": "firmada", "revision": 1,
                         "nombre": "HU.pdf", "extension": "pdf", "tipo_contenido": "application/pdf", "tamano": 10,
                         "sha256": "0" * 64, "clave": "historias/h-1/HU.pdf"})
    return motor


def test_reset_deletes_story_data_and_local_users_once(tmp_path):
    motor = _base(tmp_path)
    almacen = _Almacen()

    resultado = aplicar_reinicio(motor, almacenamiento=almacen, token="2026-12-01")

    assert resultado["documento_hu"] == 1 and resultado["usuarios_sin_entra"] == 1
    assert almacen.borrado == ["historias/h-1/HU.pdf"]
    assert _cantidad(motor, "documento_hu") == 0 and _cantidad(motor, "historia") == 0
    with motor.connect() as conexion:
        nombres = [fila.nombre for fila in conexion.execute(select(usuario.c.nombre))]
        evento = conexion.execute(select(bitacora_seguridad.c.evento).where(bitacora_seguridad.c.evento == "usuario_baja")).all()
        roles = conexion.execute(select(func.count()).select_from(rol)).scalar()
    assert nombres == ["Persona Entra"] and len(evento) == 1 and roles >= 4
    assert _cantidad(motor, "sistema") == 1 and _cantidad(motor, "fuente_sistema") > 0  # los sistemas se conservan

    # Reiniciar el servicio con el mismo texto no vuelve a borrar; sin texto, tampoco.
    assert aplicar_reinicio(motor, almacenamiento=almacen, token="2026-12-01") is None
    assert aplicar_reinicio(motor, almacenamiento=almacen, token="") is None


def test_local_users_are_kept_without_an_active_entra_administrator(tmp_path):
    motor = _base(tmp_path, con_admin_entra=False)

    resultado = aplicar_reinicio(motor, token="otro")

    assert resultado["usuarios_sin_entra"] == 0
    assert _cantidad(motor, "usuario") == 2


def test_reset_respects_foreign_keys_like_mysql(tmp_path):
    """Una lección apunta a su solicitud de cambio, que apunta a la HU aprobada: con las llaves foráneas activas
    (como en MySQL/TiDB) el reinicio debe borrar primero la lección."""
    from sqlalchemy import event, insert

    from agentes.analista.memory.repositorio import hu_aprobada, leccion, solicitud_cambio

    motor = _base(tmp_path)

    if motor.dialect.name == "sqlite":  # SQL Server ya aplica las llaves foráneas
        @event.listens_for(motor, "connect")
        def _activar_llave_foranea(conexion_dbapi, _registro):
            conexion_dbapi.execute("PRAGMA foreign_keys=ON")

        motor.dispose()
    ahora = "2026-12-01T00:00:00.000+00:00"
    with motor.begin() as conexion:
        conexion.execute(insert(hu_aprobada).values(
            id="hu-1", codigo="HU-MAT-001", titulo="t", tipo_informacion="x", requerimiento="r", historia="h",
            criterios="[]", aclaraciones="[]", aprobada_en=ahora))
        conexion.execute(insert(solicitud_cambio).values(
            id="sc-1", hu_id="hu-1", solicitud="s", clasificacion="menor", causa_raiz="x", creada_en=ahora))
        conexion.execute(insert(leccion).values(
            id="lec-1", codigo="LEC-001", solicitud_id="sc-1", hu_id="hu-1", categoria="c", pregunta_sugerida="p",
            terminos="[]", estado="aprobada", creada_en=ahora))

    resultado = aplicar_reinicio(motor, almacenamiento=_Almacen(), token="2026-12-01")

    assert (resultado["leccion"], resultado["solicitud_cambio"], resultado["hu_aprobada"]) == (1, 1, 1)
    assert _cantidad(motor, "leccion") == 0 and _cantidad(motor, "solicitud_cambio") == 0


def test_if_the_database_refuses_nothing_is_deleted_and_files_stay(tmp_path, monkeypatch):
    from agentes.analista.memory import reinicio_datos

    motor = _base(tmp_path)
    almacen = _Almacen()

    def _falla(*_args, **_kwargs):
        raise RuntimeError("la base rechazó el borrado")

    monkeypatch.setattr(reinicio_datos, "_borrar_usuario_local", _falla)
    with pytest.raises(RuntimeError):
        aplicar_reinicio(motor, almacenamiento=almacen, token="2026-12-01")
    assert _cantidad(motor, "documento_hu") == 1  # la transacción se deshizo
    assert almacen.borrado == []  # y los archivos no se tocaron


def test_security_log_reset_leaves_one_entry_and_runs_once(tmp_path):
    from agentes.analista.memory.reinicio_datos import aplicar_reinicio_bitacora

    motor = _base(tmp_path)
    antes = _cantidad(motor, "bitacora_seguridad")
    assert antes > 0

    assert aplicar_reinicio_bitacora(motor, token="2026-12-01") == antes
    with motor.connect() as conexion:
        [fila] = conexion.execute(select(bitacora_seguridad)).all()
    assert (fila.evento, fila.autor) == ("bitacora_reiniciada", "Sistema")
    # El mismo texto no vuelve a vaciarla, ni se confunde con el reinicio de datos.
    assert aplicar_reinicio_bitacora(motor, token="2026-12-01") is None
    assert aplicar_reinicio(motor, token="2026-12-01") is not None
