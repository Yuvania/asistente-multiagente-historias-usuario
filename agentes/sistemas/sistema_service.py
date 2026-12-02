"""Alta de sistemas y sus fuentes (glosario, reglas y mapa de módulos).

Flujo: se registra el sistema con su repositorio y queda activo (aparece al crear una HU) → se lee el código
(solo lectura) y se generan las fuentes, vigentes de inmediato, sin nada que aprobar. La persona puede editar
o eliminar cualquiera y agregar las suyas; revisar que estén bien es responsabilidad de ella.

«Revisar el código» vuelve a leerlo: agrega lo nuevo, actualiza lo que vino del código y quita lo que el
código ya no tiene. No toca lo escrito o editado a mano ni vuelve a crear lo que la persona eliminó, y no
agrega un término que ya exista con el mismo nombre (para no duplicarlo).
"""
from __future__ import annotations

import logging
import os
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agentes.conocimiento.repositorio_codigo import (
    PROJECT_ROOT, RAIZ_PREDETERMINADA, RepositorioCodigoError, ResultadoSincronizacion, sincronizar, validar_url,
)
from agentes.sistemas.extraccion import LISTA_TIPO, Propuesta, proponer_fuente
from agentes.sistemas.repositorio_sistema import (
    ESTADO_FUENTE_ACTIVA, ESTADO_FUENTE_ELIMINADA, ESTADO_SISTEMA_ACTIVO, ORIGEN_CARGA_INICIAL, ORIGEN_CODIGO,
    ORIGEN_MANUAL, RepositorioSistema, ahora,
)

logger = logging.getLogger(__name__)

CARPETA_SISTEMA = "repositorio_sistema"
NOMBRE_SEMILLA = "Matrícula Demo"
URL_SEMILLA = "https://github.com/Yuvania/sistema-matricula-demo.git"
# Lo que ve la persona de cada fuente: sin evidencia ni datos técnicos del código.
CAMPO_VISIBLE = ("id", "tipo", "titulo", "texto", "origen")

Sincronizador = Callable[[str, str, str], ResultadoSincronizacion]


class SistemaError(Exception):
    """Una regla de los sistemas no se cumple. El mensaje es para la persona usuaria."""

    def __init__(self, mensaje: str, *, no_encontrado: bool = False) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.no_encontrado = no_encontrado


def _quien(usuario: dict[str, Any] | None) -> str | None:
    return ((usuario or {}).get("nombre") or "")[:120] or None


def _limpio(texto: Any, maximo: int) -> str:
    return re.sub(r"\s+", " ", str(texto or "")).strip()[:maximo]


def _clave_titulo(texto: Any) -> str:
    """Para no duplicar: «Estudiante», «estudiante » y «ESTUDIANTE» son el mismo término."""
    return _limpio(texto, 200).casefold()


class SistemaService:
    def __init__(
        self, repositorio: RepositorioSistema, *, project_root: Path | None = None,
        sincronizador: Sincronizador | None = None,
    ) -> None:
        self.repositorio = repositorio
        self.project_root = (project_root or PROJECT_ROOT).resolve()
        self._sincronizador = sincronizador or self._sincronizar_git

    # --- Consultas ---------------------------------------------------------------------------------
    def listar(self) -> list[dict[str, Any]]:
        conteo = self.repositorio.conteo()
        return [self._con_resumen(item, conteo.get(item["id"], {})) for item in self.repositorio.listar_sistema()]

    def listar_activo(self) -> list[dict[str, Any]]:
        """Los sistemas que se pueden elegir al crear o editar una HU."""
        return [{"id": item["id"], "nombre": item["nombre"], "descripcion": item.get("descripcion") or ""}
                for item in self.repositorio.listar_sistema() if item["estado"] == ESTADO_SISTEMA_ACTIVO]

    def obtener(self, sistema_id: str) -> dict[str, Any]:
        item = self._exigir(sistema_id)
        vigente = [f for f in self.repositorio.listar_fuente(sistema_id) if f["estado"] == ESTADO_FUENTE_ACTIVA]
        vigente.sort(key=lambda fuente: str(fuente["titulo"]).casefold())
        conteo = {tipo: {ESTADO_FUENTE_ACTIVA: sum(1 for f in vigente if f["tipo"] == tipo)} for tipo in LISTA_TIPO}
        return {**self._con_resumen(item, conteo), "fuentes": {
            tipo: [{campo: f[campo] for campo in CAMPO_VISIBLE} for f in vigente if f["tipo"] == tipo]
            for tipo in LISTA_TIPO}}

    def _con_resumen(self, item: dict[str, Any], conteo: dict[str, dict[str, int]]) -> dict[str, Any]:
        resumen = {tipo: {"total": conteo.get(tipo, {}).get(ESTADO_FUENTE_ACTIVA, 0)} for tipo in LISTA_TIPO}
        return {**item, "resumen": resumen, "aparece_en_hu": item["estado"] == ESTADO_SISTEMA_ACTIVO}

    def _exigir(self, sistema_id: str) -> dict[str, Any]:
        item = self.repositorio.obtener_sistema(sistema_id)
        if item is None:
            raise SistemaError("El sistema no existe.", no_encontrado=True)
        return item

    # --- Alta y lectura del código -----------------------------------------------------------------
    def registrar(self, datos: dict[str, Any], usuario: dict[str, Any] | None) -> dict[str, Any]:
        nombre = _limpio(datos.get("nombre"), 120)
        if len(nombre) < 2:
            raise SistemaError("Escriba el nombre del sistema.")
        if self.repositorio.existe_nombre(nombre):
            raise SistemaError(f"Ya existe un sistema llamado «{nombre}».")
        url = _limpio(datos.get("repositorio_url"), 300)
        if not url:
            raise SistemaError("Indique el repositorio de código del sistema.")
        try:
            url = validar_url(url)
        except RepositorioCodigoError as exc:
            raise SistemaError(str(exc)) from None
        rama = _limpio(datos.get("rama"), 100) or "main"
        item = self.repositorio.insertar_sistema({
            "nombre": nombre, "descripcion": _limpio(datos.get("descripcion"), 500) or None,
            "repositorio_url": url, "rama": rama, "creado_por": _quien(usuario),
        })
        return self.revisar_codigo(item["id"], usuario)

    def revisar_codigo(self, sistema_id: str, usuario: dict[str, Any] | None = None) -> dict[str, Any]:
        """Lee el código y actualiza las propuestas. Devuelve el sistema con lo que encontró."""
        item = self._exigir(sistema_id)
        aviso = None
        try:
            raiz, commit = self._raiz_codigo(item)
            lista_propuesta = proponer_fuente(raiz)
        except (RepositorioCodigoError, OSError) as exc:
            logger.warning("sistema_codigo_no_leido", extra={"event": "sistema_codigo_no_leido", "error": type(exc).__name__})
            aviso = f"No se pudo leer el código: {exc}" if isinstance(exc, RepositorioCodigoError) else \
                "No se pudo leer el código del sistema."
            return {**self.obtener(sistema_id), "revision": {"nuevas": 0, "actualizadas": 0, "quitadas": 0, "aviso": aviso}}
        nuevas, actualizadas, quitadas = self._fusionar(sistema_id, lista_propuesta)
        self.repositorio.actualizar_sistema(sistema_id, commit_codigo=(commit or None) and commit[:40],
                                            revisado_en=ahora())
        if not lista_propuesta:
            aviso = "El código no tiene constantes, tipos ni módulos para generar fuentes. Revise la rama o el repositorio."
        return {**self.obtener(sistema_id), "revision": {
            "nuevas": nuevas, "actualizadas": actualizadas, "quitadas": quitadas, "aviso": aviso}}

    def _raiz_codigo(self, item: dict[str, Any]) -> tuple[Path, str | None]:
        destino = f"{CARPETA_SISTEMA}/{item['id']}"
        resultado = self._sincronizador(item["repositorio_url"], item.get("rama") or "main", destino)
        return self.project_root / resultado.raiz, resultado.commit

    def _sincronizar_git(self, url: str, rama: str, destino: str) -> ResultadoSincronizacion:
        return sincronizar(url, rama, project_root=self.project_root, destino_relativo=destino)

    def _fusionar(self, sistema_id: str, lista_propuesta: list[Propuesta]) -> tuple[int, int, int]:
        """Aplica lo que dice el código hoy. Devuelve cuántas fuentes se agregaron, actualizaron y quitaron."""
        existente = self.repositorio.listar_fuente(sistema_id)
        por_simbolo = {(f["tipo"], f["simbolo"]): f for f in existente if f.get("simbolo")}
        por_clave = {(f["tipo"], f["clave"]): f for f in existente}
        por_titulo = {(f["tipo"], _clave_titulo(f["titulo"])): f for f in existente}
        visto: set[str] = set()
        nueva: list[dict[str, Any]] = []
        actualizada = 0
        for propuesta in lista_propuesta:
            actual = (por_simbolo.get((propuesta.tipo, propuesta.simbolo or propuesta.evidencia))
                      or por_clave.get((propuesta.tipo, propuesta.clave))
                      or por_titulo.get((propuesta.tipo, _clave_titulo(propuesta.titulo))))
            if actual is None:
                fila = {
                    "sistema_id": sistema_id, "tipo": propuesta.tipo, "clave": propuesta.clave[:160],
                    "simbolo": (propuesta.simbolo or propuesta.evidencia)[:160], "titulo": propuesta.titulo[:200],
                    "texto": propuesta.texto, "evidencia": propuesta.evidencia[:300], "valor": propuesta.valor,
                    "estado": ESTADO_FUENTE_ACTIVA, "origen": ORIGEN_CODIGO,
                }
                nueva.append(fila)
                # Dentro de la misma lectura tampoco se repite un término con el mismo nombre.
                por_clave[(propuesta.tipo, propuesta.clave)] = por_titulo[(propuesta.tipo, _clave_titulo(propuesta.titulo))] = {"id": None}
                continue
            if actual.get("id") is None:
                continue
            visto.add(actual["id"])
            # Lo manual (o de la carga inicial) y lo que la persona eliminó no se toca.
            if actual["origen"] != ORIGEN_CODIGO or actual["estado"] != ESTADO_FUENTE_ACTIVA:
                continue
            cambio = {"titulo": propuesta.titulo[:200], "texto": propuesta.texto,
                      "evidencia": propuesta.evidencia[:300], "valor": propuesta.valor}
            if any(actual.get(campo) != valor for campo, valor in cambio.items()):
                self.repositorio.actualizar_fuente(actual["id"], **cambio)
                actualizada += 1
        quitada = 0
        if lista_propuesta:  # si la lectura no trajo nada (rama equivocada), no se borra lo que había
            for fuente in existente:
                if (fuente["origen"] == ORIGEN_CODIGO and fuente["estado"] == ESTADO_FUENTE_ACTIVA
                        and fuente["id"] not in visto):
                    self.repositorio.borrar_fuente(fuente["id"])
                    quitada += 1
        self.repositorio.insertar_fuente(nueva)
        return len(nueva), actualizada, quitada

    # --- Lo que hace la persona: agregar, editar y eliminar ------------------------------------------
    def crear_fuente(self, sistema_id: str, tipo: str, titulo: str, texto: str,
                     usuario: dict[str, Any] | None) -> dict[str, Any]:
        self._exigir(sistema_id)
        if tipo not in LISTA_TIPO:
            raise SistemaError("Tipo de fuente no válido.")
        titulo_limpio, texto_limpio = self._validar_texto(titulo, texto)
        existente = self.repositorio.listar_fuente(sistema_id, tipo)
        igual = next((f for f in existente if _clave_titulo(f["titulo"]) == _clave_titulo(titulo_limpio)
                      or f["clave"] == titulo_limpio.casefold()[:160]), None)
        marca = {"revisado_por": _quien(usuario), "revisado_en": ahora()}
        if igual is not None and igual["estado"] == ESTADO_FUENTE_ACTIVA:
            raise SistemaError(f"Ya existe «{igual['titulo']}». Edítelo en lugar de agregarlo otra vez.")
        if igual is not None:
            # Estaba eliminado: vuelve como manual con el texto nuevo.
            self.repositorio.actualizar_fuente(igual["id"], titulo=titulo_limpio, texto=texto_limpio,
                                               estado=ESTADO_FUENTE_ACTIVA, origen=ORIGEN_MANUAL, **marca)
            return self._visible(self.repositorio.obtener_fuente(sistema_id, igual["id"]))
        self.repositorio.insertar_fuente([{
            "sistema_id": sistema_id, "tipo": tipo, "clave": titulo_limpio.casefold()[:160], "simbolo": None,
            "titulo": titulo_limpio, "texto": texto_limpio, "evidencia": "Agregado a mano", "origen": ORIGEN_MANUAL,
            **marca,
        }])
        creada = next(f for f in self.repositorio.listar_fuente(sistema_id, tipo)
                      if f["clave"] == titulo_limpio.casefold()[:160])
        return self._visible(creada)

    def editar_fuente(self, sistema_id: str, fuente_id: str, titulo: str, texto: str,
                      usuario: dict[str, Any] | None) -> dict[str, Any]:
        fuente = self._exigir_fuente(sistema_id, fuente_id)
        titulo_limpio, texto_limpio = self._validar_texto(titulo, texto)
        otra = next((f for f in self.repositorio.listar_fuente(sistema_id, fuente["tipo"])
                     if f["id"] != fuente_id and f["estado"] == ESTADO_FUENTE_ACTIVA
                     and _clave_titulo(f["titulo"]) == _clave_titulo(titulo_limpio)), None)
        if otra is not None:
            raise SistemaError(f"Ya existe «{otra['titulo']}».")
        # Al editarla pasa a ser manual: revisar el código ya no la cambia.
        self.repositorio.actualizar_fuente(fuente_id, titulo=titulo_limpio, texto=texto_limpio, origen=ORIGEN_MANUAL,
                                           revisado_por=_quien(usuario), revisado_en=ahora())
        return self._visible(self.repositorio.obtener_fuente(sistema_id, fuente_id))

    def eliminar_fuente(self, sistema_id: str, fuente_id: str, usuario: dict[str, Any] | None) -> None:
        self._exigir_fuente(sistema_id, fuente_id)
        # Se marca como eliminada (no se borra) para que revisar el código no la vuelva a crear.
        self.repositorio.actualizar_fuente(fuente_id, estado=ESTADO_FUENTE_ELIMINADA,
                                           revisado_por=_quien(usuario), revisado_en=ahora())

    def _exigir_fuente(self, sistema_id: str, fuente_id: str) -> dict[str, Any]:
        self._exigir(sistema_id)
        fuente = self.repositorio.obtener_fuente(sistema_id, fuente_id)
        if fuente is None or fuente["estado"] != ESTADO_FUENTE_ACTIVA:
            raise SistemaError("La fuente no existe.", no_encontrado=True)
        return fuente

    @staticmethod
    def _validar_texto(titulo: str, texto: str) -> tuple[str, str]:
        titulo_limpio, texto_limpio = _limpio(titulo, 200), str(texto or "").strip()[:4000]
        if len(titulo_limpio) < 2:
            raise SistemaError("Escriba el término.")
        if len(texto_limpio) < 3:
            raise SistemaError("Escriba la descripción.")
        return titulo_limpio, texto_limpio

    @staticmethod
    def _visible(fuente: dict[str, Any]) -> dict[str, Any]:
        return {campo: fuente[campo] for campo in CAMPO_VISIBLE}

    # --- Carga inicial -----------------------------------------------------------------------------
    def sembrar_matricula(self) -> None:
        """Al arrancar: Matrícula Demo se crea como cualquier sistema, con lo que se lee de su código.

        No hay fuentes preparadas a mano: en una organización con muchos sistemas nadie las mantendría.
        Se lee la copia local del repositorio de ejemplo (la misma que revisa el Asesor Técnico), sin red.
        En una base que todavía tiene la carga hecha a mano, esa carga se reemplaza por lo del código.
        """
        if self.repositorio.hay_sistema():
            self._reemplazar_carga_inicial()
            return
        item = self.repositorio.insertar_sistema({
            "nombre": NOMBRE_SEMILLA, "descripcion": "Estudiantes, cursos, matrícula y notas",
            "repositorio_url": os.environ.get("ASESOR_REPOSITORIO_URL", "").strip() or URL_SEMILLA,
            "rama": os.environ.get("ASESOR_REPOSITORIO_RAMA", "").strip() or "main",
            "estado": ESTADO_SISTEMA_ACTIVO,
            "creado_por": "Carga inicial",
        })
        self._leer_copia_local(item["id"])

    def _reemplazar_carga_inicial(self) -> None:
        """Quita lo de la carga a mano que nadie tocó y lo genera desde el código.

        Lo que la persona editó ya es manual y se queda; lo que eliminó sigue eliminado (no vuelve).
        """
        for item in self.repositorio.listar_sistema():
            lista = [f for f in self.repositorio.listar_fuente(item["id"])
                     if f["origen"] == ORIGEN_CARGA_INICIAL and f["estado"] == ESTADO_FUENTE_ACTIVA]
            if not lista:
                continue
            for fuente in lista:
                self.repositorio.borrar_fuente(fuente["id"])
            nuevas = self._leer_copia_local(item["id"])
            logger.info("sistema_carga_inicial_reemplazada", extra={
                "event": "sistema_carga_inicial_reemplazada", "quitadas": len(lista), "nuevas": nuevas})

    def _leer_copia_local(self, sistema_id: str) -> int:
        raiz = self.project_root / RAIZ_PREDETERMINADA
        if not raiz.is_dir():
            logger.warning("sistema_semilla_sin_codigo", extra={"event": "sistema_semilla_sin_codigo"})
            return 0
        try:
            nuevas, _, _ = self._fusionar(sistema_id, proponer_fuente(raiz))
        except OSError as exc:
            logger.warning("sistema_semilla_no_leida", extra={"event": "sistema_semilla_no_leida", "error": type(exc).__name__})
            return 0
        self.repositorio.actualizar_sistema(sistema_id, revisado_en=ahora())
        return nuevas
