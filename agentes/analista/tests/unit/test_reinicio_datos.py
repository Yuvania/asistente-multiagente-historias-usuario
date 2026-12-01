"""Reinicio de los datos de prueba: borra historias, consumo y usuarios sin Entra ID una sola vez por texto."""
from __future__ import annotations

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
