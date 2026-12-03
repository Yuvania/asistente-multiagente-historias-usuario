"""Reglas de los documentos de una HU (decisiones de Negocio del 29 de noviembre de 2026).

- La firma se hace fuera de la aplicación: aquí solo se sube la HU ya firmada, para guardarla.
- Una HU aprobada pasa a «Firmada» cuando se sube su documento firmado. Una HU firmada queda cerrada: no admite
  más revisiones, ediciones, solicitudes de cambio ni se elimina (lo valida el servidor, no solo la pantalla).
- Sobre una HU firmada solo se puede crear una HU nueva (sin vínculo con la original, cuando cambia la
  funcionalidad) o adjuntar una adenda (cuando el cambio es solo de forma).
- Al subir una adenda es obligatorio escribir la lección aprendida: se registra como cambio «adenda» con su
  lección, que entra aprobada (la escribe una persona con el permiso) y la consultan los agentes después.
- «Otro» (minuta, correo de Negocio, anexo…) se adjunta en cualquier estado, con una descripción opcional, y no
  cambia el estado de la HU. Adjuntar a tiempo la HU firmada y las adendas es responsabilidad del Product Owner.
- Solo PDF, Word (.docx) y Excel (.xlsx), sin macros y de hasta 10 MB.
"""
from __future__ import annotations

import hashlib
import logging
from typing import Any

from agentes.analista.memory.repositorio import CATEGORIAS, RepositorioError, RepositorioHU, detect_personal_data
from agentes.documentos.almacenamiento_service import Almacenamiento, AlmacenamientoError
from agentes.documentos.repositorio_documento import (
    RESUMEN_VACIO, TIPO_ADENDA, TIPO_FIRMADA, TIPO_OTRO, RepositorioDocumento,
)
from agentes.documentos.validacion import (
    LISTA_FORMATO, DocumentoInvalidoError, nombre_seguro, tamano_maximo_bytes, validar_documento,
)

logger = logging.getLogger(__name__)

ESTADO_APROBADA = "aprobada"
# Campos de la historia de trabajo que pueden cambiar aunque esté firmada: el seguimiento (bitácora), la marca de
# quién guardó y el resumen de documentos que agrega el servidor.
# Lo que puede cambiar en una HU firmada: la bitácora y los campos que fija el servidor al guardar
# (autor, fechas y estado; ver agentes/historias/campos_servidor.py), que el navegador no controla.
CAMPO_LIBRE_FIRMADA = frozenset({"bitacora", "updatedAt", "updatedBy", "documentos", "createdAt", "createdBy",
                                 "status", "approvedAt", "repositorySynced"})
CAMPO_RESUMEN = "documentos"
_NOMBRE_FORMATO = {formato.extension: formato.nombre for formato in LISTA_FORMATO}

CODIGO_HU_FIRMADA = "HU_FIRMADA"
CODIGO_DOCUMENTO_INVALIDO = "DOCUMENTO_INVALIDO"
CODIGO_DOCUMENTO_GRANDE = "DOCUMENTO_DEMASIADO_GRANDE"
CODIGO_DOCUMENTO_DUPLICADO = "DOCUMENTO_DUPLICADO"
CODIGO_DOCUMENTO_NO_ENCONTRADO = "DOCUMENTO_NO_ENCONTRADO"
CODIGO_ALMACENAMIENTO_NO_CONFIGURADO = "ALMACENAMIENTO_NO_CONFIGURADO"
CODIGO_ALMACENAMIENTO_NO_DISPONIBLE = "ALMACENAMIENTO_NO_DISPONIBLE"


class DocumentoError(Exception):
    """Una regla de los documentos no se cumple. El mensaje es para la persona usuaria."""

    def __init__(self, codigo: str, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


MENSAJE_FIRMADA = ("La HU ya está firmada: no admite más revisiones ni cambios. Si cambia la funcionalidad, cree "
                   "una HU nueva; si el cambio es solo de forma, adjunte una adenda.")


class DocumentoService:
    def __init__(self, repositorio: RepositorioHU, documentos: RepositorioDocumento,
                 almacenamiento: Almacenamiento | None) -> None:
        self.repositorio = repositorio
        self.documentos = documentos
        self.almacenamiento = almacenamiento

    @property
    def configurado(self) -> bool:
        return self.almacenamiento is not None

    # --- Estado de la HU -------------------------------------------------------------------------------
    def resumen(self, historia_id: str) -> dict[str, Any]:
        return self.documentos.resumen(historia_id).get(historia_id) or dict(RESUMEN_VACIO)

    def resumen_todas(self) -> dict[str, dict[str, Any]]:
        return self.documentos.resumen()

    def esta_firmada(self, historia_id: str) -> bool:
        return bool(self.resumen(historia_id)["firmada"])

    def exigir_no_firmada(self, historia_id: str, mensaje: str = MENSAJE_FIRMADA) -> None:
        if historia_id and self.esta_firmada(str(historia_id)):
            raise DocumentoError(CODIGO_HU_FIRMADA, mensaje)

    def exigir_contenido_sin_cambio(self, historia_id: str, nueva: dict[str, Any]) -> None:
        """Una HU firmada solo acepta cambios en su bitácora; el resto debe quedar igual."""
        if not self.esta_firmada(historia_id):
            return
        actual = self.repositorio.obtener_historia(historia_id) or {}

        def contenido(datos: dict[str, Any]) -> dict[str, Any]:
            return {clave: valor for clave, valor in datos.items() if clave not in CAMPO_LIBRE_FIRMADA}

        if contenido(actual) != contenido(nueva):
            raise DocumentoError(CODIGO_HU_FIRMADA, MENSAJE_FIRMADA)

    # --- Consulta --------------------------------------------------------------------------------------
    def listar(self, historia_id: str) -> dict[str, Any]:
        return {
            "documentos": [self._publico(item) for item in self.documentos.listar(historia_id)],
            "resumen": self.resumen(historia_id),
            "almacenamiento_configurado": self.configurado,
            "tamano_maximo_mb": tamano_maximo_bytes() // (1024 * 1024),
            "formatos": [{"extension": formato.extension, "nombre": formato.nombre} for formato in LISTA_FORMATO],
            "categorias_leccion": list(CATEGORIAS),
        }

    def descargar(self, historia_id: str, documento_id: str) -> tuple[dict[str, Any], bytes]:
        documento = self._vigente(historia_id, documento_id)
        contenido = self._almacen().leer(documento["clave"])
        if hashlib.sha256(contenido).hexdigest() != documento["sha256"]:
            logger.warning("documento_alterado", extra={"event": "documento_alterado", "documento_id": documento_id})
            raise DocumentoError(CODIGO_ALMACENAMIENTO_NO_DISPONIBLE,
                                 "El archivo guardado no coincide con el que se subió. Avise a quien administra la aplicación.")
        return documento, contenido

    # --- Subir -----------------------------------------------------------------------------------------
    def subir_firmada(self, historia_id: str, *, nombre: str, contenido: bytes, usuario: dict[str, Any]) -> dict[str, Any]:
        historia = self._historia(historia_id)
        if historia.get("status") != ESTADO_APROBADA:
            raise DocumentoError(CODIGO_DOCUMENTO_INVALIDO, "Solo se adjunta la HU firmada cuando la HU está aprobada.")
        self._en_repositorio(historia_id)
        if self.esta_firmada(historia_id):
            raise DocumentoError(CODIGO_DOCUMENTO_DUPLICADO,
                                 "La HU ya tiene su documento firmado. Si se equivocó de archivo, elimínelo y súbalo de nuevo.")
        return self._guardar(historia, TIPO_FIRMADA, nombre, contenido, usuario)

    def subir_adenda(self, historia_id: str, *, nombre: str, contenido: bytes, usuario: dict[str, Any],
                     motivo: str, leccion: str, categoria: str) -> dict[str, Any]:
        historia = self._historia(historia_id)
        if not self.esta_firmada(historia_id):
            raise DocumentoError(CODIGO_DOCUMENTO_INVALIDO,
                                 "Una adenda solo se adjunta a una HU firmada. Mientras no esté firmada, haga una revisión.")
        motivo, leccion = (motivo or "").strip(), (leccion or "").strip()
        if len(motivo) < 10:
            raise DocumentoError(CODIGO_DOCUMENTO_INVALIDO, "Explique qué cambia la adenda (al menos 10 caracteres).")
        if len(leccion) < 10:
            raise DocumentoError(CODIGO_DOCUMENTO_INVALIDO,
                                 "La lección aprendida es obligatoria: explique por qué fue necesaria la adenda.")
        if len(motivo) > 2000 or len(leccion) > 500:
            raise DocumentoError(CODIGO_DOCUMENTO_INVALIDO, "El motivo admite 2000 caracteres y la lección, 500.")
        if categoria not in CATEGORIAS:
            raise DocumentoError(CODIGO_DOCUMENTO_INVALIDO, "Elija la categoría de la lección aprendida.")
        hallazgo = detect_personal_data(motivo, leccion)
        if hallazgo:
            raise DocumentoError(CODIGO_DOCUMENTO_INVALIDO, "El texto parece contener datos personales ("
                                 + ", ".join(hallazgo) + "). Anonimícelo antes de guardarlo.")
        return self._guardar(historia, TIPO_ADENDA, nombre, contenido, usuario,
                             adenda={"motivo": motivo, "leccion": leccion, "categoria": categoria})

    def subir_otro(self, historia_id: str, *, nombre: str, contenido: bytes, usuario: dict[str, Any],
                   descripcion: str = "") -> dict[str, Any]:
        historia = self._historia(historia_id)
        descripcion = (descripcion or "").strip()
        if len(descripcion) > 300:
            raise DocumentoError(CODIGO_DOCUMENTO_INVALIDO, "La descripción admite 300 caracteres.")
        hallazgo = detect_personal_data(descripcion) if descripcion else []
        if hallazgo:
            raise DocumentoError(CODIGO_DOCUMENTO_INVALIDO, "La descripción parece contener datos personales ("
                                 + ", ".join(hallazgo) + "). Anonimícela antes de guardarla.")
        return self._guardar(historia, TIPO_OTRO, nombre, contenido, usuario, descripcion=descripcion or None)

    def _guardar(self, historia: dict[str, Any], tipo: str, nombre: str, contenido: bytes, usuario: dict[str, Any],
                 *, adenda: dict[str, str] | None = None, descripcion: str | None = None) -> dict[str, Any]:
        almacen = self._almacen()
        nombre = nombre_seguro(nombre)
        try:
            formato = validar_documento(nombre, contenido)
        except DocumentoInvalidoError as exc:
            raise DocumentoError(CODIGO_DOCUMENTO_GRANDE if exc.demasiado_grande else CODIGO_DOCUMENTO_INVALIDO,
                                 exc.mensaje) from exc
        historia_id = str(historia["id"])
        huella = hashlib.sha256(contenido).hexdigest()
        if self.documentos.hay_igual(historia_id, huella):
            raise DocumentoError(CODIGO_DOCUMENTO_DUPLICADO, "Ese mismo archivo ya está adjunto a esta HU.")
        documento_id = self.documentos.nuevo_id()
        clave = f"historias/{historia_id}/{documento_id}{formato.extension}"
        self._ejecutar(lambda: almacen.guardar(clave, contenido, formato.tipo_contenido))
        try:
            leccion_id = None
            if adenda is not None:
                cambio = self.repositorio.registrar_cambio(
                    hu_id=historia_id, solicitud=f"Adenda de forma: {adenda['motivo']}", clasificacion="adenda",
                    causa_raiz=adenda["categoria"], pregunta_sugerida=adenda["leccion"],
                )
                leccion_id = cambio.get("leccion_id")
                if leccion_id:
                    self.repositorio.decidir_leccion(leccion_id, "aprobar")
            guardado = self.documentos.insertar({
                "id": documento_id, "historia_id": historia_id, "tipo": tipo,
                "revision": _revision(historia), "nombre": nombre, "extension": formato.extension,
                "tipo_contenido": formato.tipo_contenido, "tamano": len(contenido), "sha256": huella, "clave": clave,
                "motivo": adenda["motivo"] if adenda else descripcion, "leccion_id": leccion_id,
                "leccion": adenda["leccion"] if adenda else None,
                "subido_por": (usuario.get("nombre") or "")[:120] or None,
                "subido_por_usuario": (str(usuario.get("id") or ""))[:60] or None,
            })
        except Exception:
            # Sin registro no hay documento: se quita el archivo para no dejarlo huérfano.
            self._borrar_sin_fallar(clave)
            raise
        logger.info("documento_subido", extra={"event": "documento_subido", "tipo": tipo, "tamano": len(contenido)})
        return self._publico(guardado)

    # --- Eliminar --------------------------------------------------------------------------------------
    def eliminar(self, historia_id: str, documento_id: str, *, usuario: dict[str, Any]) -> None:
        documento = self._vigente(historia_id, documento_id)
        if documento["tipo"] == TIPO_FIRMADA and self.resumen(historia_id)["adendas"] > 0:
            raise DocumentoError(CODIGO_HU_FIRMADA,
                                 "La HU firmada tiene adendas: elimínelas primero si de verdad debe quitar el documento firmado.")
        self._ejecutar(lambda: self._almacen().borrar(documento["clave"]))
        self.documentos.marcar_eliminado(documento_id, por=usuario.get("nombre"))
        logger.info("documento_eliminado", extra={"event": "documento_eliminado", "tipo": documento["tipo"]})

    # --- Apoyo -----------------------------------------------------------------------------------------
    def _almacen(self) -> Almacenamiento:
        if self.almacenamiento is None:
            raise DocumentoError(CODIGO_ALMACENAMIENTO_NO_CONFIGURADO,
                                 "El almacenamiento de documentos no está configurado. Avise a quien administra la aplicación.")
        return self.almacenamiento

    @staticmethod
    def _ejecutar(operacion) -> None:
        try:
            operacion()
        except AlmacenamientoError as exc:
            raise DocumentoError(CODIGO_ALMACENAMIENTO_NO_DISPONIBLE, str(exc)) from exc

    def _borrar_sin_fallar(self, clave: str) -> None:
        try:
            self._almacen().borrar(clave)
        except (AlmacenamientoError, DocumentoError) as exc:
            logger.warning("documento_huerfano", extra={"event": "documento_huerfano", "error": type(exc).__name__})

    def _historia(self, historia_id: str) -> dict[str, Any]:
        historia = self.repositorio.obtener_historia(historia_id)
        if historia is None:
            raise DocumentoError(CODIGO_DOCUMENTO_NO_ENCONTRADO, "La historia no existe.")
        return historia

    def _en_repositorio(self, historia_id: str) -> None:
        try:
            self.repositorio.obtener_hu(historia_id)
        except RepositorioError as exc:
            raise DocumentoError(CODIGO_DOCUMENTO_INVALIDO,
                                 "La HU no está en el Repositorio de HU: apruébela antes de adjuntar la firmada.") from exc

    def _vigente(self, historia_id: str, documento_id: str) -> dict[str, Any]:
        documento = self.documentos.obtener(documento_id)
        if documento is None or documento["historia_id"] != historia_id or documento["eliminado_en"]:
            raise DocumentoError(CODIGO_DOCUMENTO_NO_ENCONTRADO, "El documento no existe.")
        return documento

    @staticmethod
    def _publico(documento: dict[str, Any]) -> dict[str, Any]:
        """Lo que ve la persona: sin la clave del almacenamiento ni el usuario interno."""
        return {
            "id": documento["id"], "tipo": documento["tipo"], "revision": documento["revision"],
            "nombre": documento["nombre"], "formato": _NOMBRE_FORMATO.get(documento["extension"], documento["extension"]),
            "extension": documento["extension"], "tamano": documento["tamano"], "sha256": documento["sha256"],
            "motivo": documento["motivo"], "leccion": documento["leccion"],
            "subido_por": documento["subido_por"], "subido_en": documento["subido_en"],
        }


def _revision(historia: dict[str, Any]) -> int:
    try:
        valor = int(historia.get("revision") or 1)
    except (TypeError, ValueError):
        valor = 1
    return max(valor, 1)

