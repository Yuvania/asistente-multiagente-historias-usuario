"""Alta de sistemas y revisión de sus fuentes.

Flujo: se registra el sistema con su repositorio → se lee el código (solo lectura) y se proponen el glosario,
las reglas y el mapa de módulos → el Product Owner aprueba, edita o descarta cada propuesta → publica. Un
sistema publicado aparece al crear una HU. Cuando el código cambia («Revisar el código»), las reglas aprobadas
cuyo valor ya no coincide quedan como «cambió en el código» hasta que alguien decida.
"""
from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agentes.conocimiento.repositorio_codigo import (
    PROJECT_ROOT, RAIZ_PREDETERMINADA, RepositorioCodigoError, ResultadoSincronizacion, sincronizar, validar_url,
)
from agentes.sistemas.extraccion import LISTA_TIPO, TIPO_GLOSARIO, TIPO_MODULO, TIPO_REGLA, Propuesta, proponer_fuente
from agentes.sistemas.repositorio_sistema import (
    ESTADO_FUENTE_APROBADA, ESTADO_FUENTE_CAMBIO, ESTADO_FUENTE_DESCARTADA, ESTADO_FUENTE_POR_REVISAR,
    ESTADO_SISTEMA_ACTIVO, LISTA_ESTADO_PENDIENTE, RepositorioSistema, ahora,
)

logger = logging.getLogger(__name__)

CARPETA_SISTEMA = "repositorio_sistema"
SIN_CODIGO = "(ya no está en el código)"
NOMBRE_SEMILLA = "Matrícula Demo"
URL_SEMILLA = "https://github.com/Yuvania/sistema-matricula-demo.git"
LISTA_ACCION_FUENTE = ("aprobar", "descartar", "aceptar_cambio", "mantener", "editar")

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
        lista_fuente = self.repositorio.listar_fuente(sistema_id)
        conteo: dict[str, dict[str, int]] = {}
        for fuente in lista_fuente:
            conteo.setdefault(fuente["tipo"], {}).setdefault(fuente["estado"], 0)
            conteo[fuente["tipo"]][fuente["estado"]] += 1
        orden = {ESTADO_FUENTE_CAMBIO: 0, ESTADO_FUENTE_POR_REVISAR: 1, ESTADO_FUENTE_APROBADA: 2, ESTADO_FUENTE_DESCARTADA: 3}
        lista_fuente.sort(key=lambda fuente: (orden.get(fuente["estado"], 9), fuente["clave"]))
        return {**self._con_resumen(item, conteo), "fuentes": {tipo: [f for f in lista_fuente if f["tipo"] == tipo]
                                                               for tipo in LISTA_TIPO}}

    def _con_resumen(self, item: dict[str, Any], conteo: dict[str, dict[str, int]]) -> dict[str, Any]:
        resumen = {
            tipo: {"aprobadas": conteo.get(tipo, {}).get(ESTADO_FUENTE_APROBADA, 0)
                   + conteo.get(tipo, {}).get(ESTADO_FUENTE_CAMBIO, 0),
                   "total": sum(cantidad for estado, cantidad in conteo.get(tipo, {}).items()
                                if estado != ESTADO_FUENTE_DESCARTADA)}
            for tipo in LISTA_TIPO
        }
        pendiente = sum(conteo.get(tipo, {}).get(ESTADO_FUENTE_POR_REVISAR, 0) for tipo in LISTA_TIPO)
        cambio = sum(conteo.get(tipo, {}).get(ESTADO_FUENTE_CAMBIO, 0) for tipo in LISTA_TIPO)
        return {**item, "resumen": resumen, "pendientes": pendiente, "cambios": cambio,
                "aparece_en_hu": item["estado"] == ESTADO_SISTEMA_ACTIVO}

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
            return {**self.obtener(sistema_id), "revision": {"nuevas": 0, "cambios": 0, "aviso": aviso}}
        nuevas, cambios = self._fusionar(sistema_id, lista_propuesta)
        self.repositorio.actualizar_sistema(sistema_id, commit_codigo=(commit or None) and commit[:40],
                                            revisado_en=ahora())
        if not lista_propuesta:
            aviso = "El código no tiene constantes, tipos ni módulos que proponer. Revise la rama o el repositorio."
        return {**self.obtener(sistema_id), "revision": {"nuevas": nuevas, "cambios": cambios, "aviso": aviso}}

    def _raiz_codigo(self, item: dict[str, Any]) -> tuple[Path, str | None]:
        destino = f"{CARPETA_SISTEMA}/{item['id']}"
        resultado = self._sincronizador(item["repositorio_url"], item.get("rama") or "main", destino)
        return self.project_root / resultado.raiz, resultado.commit

    def _sincronizar_git(self, url: str, rama: str, destino: str) -> ResultadoSincronizacion:
        return sincronizar(url, rama, project_root=self.project_root, destino_relativo=destino)

    def _fusionar(self, sistema_id: str, lista_propuesta: list[Propuesta]) -> tuple[int, int]:
        """Agrega lo nuevo como «por revisar» y marca «cambió» lo aprobado cuyo valor ya no coincide."""
        existente = self.repositorio.listar_fuente(sistema_id)
        por_simbolo = {(f["tipo"], f["simbolo"]): f for f in existente if f.get("simbolo")}
        por_clave = {(f["tipo"], f["clave"]): f for f in existente}
        visto: set[str] = set()
        nueva: list[dict[str, Any]] = []
        cambio = 0
        for propuesta in lista_propuesta:
            actual = (por_simbolo.get((propuesta.tipo, propuesta.simbolo or propuesta.evidencia))
                      or por_clave.get((propuesta.tipo, propuesta.clave)))
            if actual is None:
                nueva.append({
                    "sistema_id": sistema_id, "tipo": propuesta.tipo, "clave": propuesta.clave[:160],
                    "simbolo": (propuesta.simbolo or propuesta.evidencia)[:160], "titulo": propuesta.titulo[:200],
                    "texto": propuesta.texto, "evidencia": propuesta.evidencia[:300], "valor": propuesta.valor,
                    "confianza": propuesta.confianza, "estado": ESTADO_FUENTE_POR_REVISAR, "origen": "codigo",
                })
                por_clave[(propuesta.tipo, propuesta.clave)] = {"id": None}
                continue
            if actual.get("id") is None:
                continue
            visto.add(actual["id"])
            if actual["estado"] == ESTADO_FUENTE_POR_REVISAR:
                self.repositorio.actualizar_fuente(actual["id"], texto=propuesta.texto, valor=propuesta.valor,
                                                   evidencia=propuesta.evidencia[:300])
            elif actual["estado"] in (ESTADO_FUENTE_APROBADA, ESTADO_FUENTE_CAMBIO):
                if actual.get("valor") is None:
                    self.repositorio.actualizar_fuente(actual["id"], valor=propuesta.valor)
                elif propuesta.valor is not None and propuesta.valor != actual["valor"]:
                    self.repositorio.actualizar_fuente(actual["id"], estado=ESTADO_FUENTE_CAMBIO,
                                                       valor_codigo=propuesta.valor)
                    cambio += 1
                elif actual["estado"] == ESTADO_FUENTE_CAMBIO:
                    self.repositorio.actualizar_fuente(actual["id"], estado=ESTADO_FUENTE_APROBADA, valor_codigo=None)
        for fuente in existente:
            # Una regla aprobada con valor cuya constante ya no aparece: el código la quitó.
            if (fuente["tipo"] == TIPO_REGLA and fuente["id"] not in visto and fuente.get("valor") is not None
                    and fuente["estado"] == ESTADO_FUENTE_APROBADA and fuente.get("simbolo", "").isupper()):
                self.repositorio.actualizar_fuente(fuente["id"], estado=ESTADO_FUENTE_CAMBIO, valor_codigo=SIN_CODIGO)
                cambio += 1
        self.repositorio.insertar_fuente(nueva)
        return len(nueva), cambio

    # --- Revisión del Product Owner ----------------------------------------------------------------
    def decidir(self, sistema_id: str, fuente_id: str, accion: str, usuario: dict[str, Any] | None,
                titulo: str | None = None, texto: str | None = None) -> dict[str, Any]:
        self._exigir(sistema_id)
        fuente = self.repositorio.obtener_fuente(sistema_id, fuente_id)
        if fuente is None:
            raise SistemaError("La fuente no existe.", no_encontrado=True)
        if accion not in LISTA_ACCION_FUENTE:
            raise SistemaError("Acción no válida.")
        marca = {"revisado_por": _quien(usuario), "revisado_en": ahora()}
        if accion == "editar":
            titulo_limpio, texto_limpio = _limpio(titulo, 200), str(texto or "").strip()[:4000]
            if len(titulo_limpio) < 2 or len(texto_limpio) < 3:
                raise SistemaError("Escriba el título y el texto de la fuente.")
            self.repositorio.actualizar_fuente(fuente_id, titulo=titulo_limpio, texto=texto_limpio, origen="manual", **marca)
        elif accion == "aprobar":
            self.repositorio.actualizar_fuente(fuente_id, estado=ESTADO_FUENTE_APROBADA, **marca)
        elif accion == "descartar":
            self.repositorio.actualizar_fuente(fuente_id, estado=ESTADO_FUENTE_DESCARTADA, **marca)
        elif fuente["estado"] != ESTADO_FUENTE_CAMBIO:
            raise SistemaError("Esta fuente no tiene un cambio del código por revisar.")
        elif accion == "aceptar_cambio":
            nuevo = fuente.get("valor_codigo")
            texto_nuevo = fuente["texto"]
            if nuevo and nuevo != SIN_CODIGO and fuente.get("valor"):
                texto_nuevo = texto_nuevo.replace(str(fuente["valor"]), str(nuevo))
            estado = ESTADO_FUENTE_DESCARTADA if nuevo == SIN_CODIGO else ESTADO_FUENTE_APROBADA
            self.repositorio.actualizar_fuente(fuente_id, estado=estado, valor=None if nuevo == SIN_CODIGO else nuevo,
                                               valor_codigo=None, texto=texto_nuevo, **marca)
        else:  # mantener: el texto aprobado sigue vigente; se aceptará el valor del código como referencia
            self.repositorio.actualizar_fuente(fuente_id, estado=ESTADO_FUENTE_APROBADA,
                                               valor=fuente.get("valor_codigo") if fuente.get("valor_codigo") != SIN_CODIGO else None,
                                               valor_codigo=None, **marca)
        return self.repositorio.obtener_fuente(sistema_id, fuente_id)

    def publicar(self, sistema_id: str, usuario: dict[str, Any] | None) -> dict[str, Any]:
        self._exigir(sistema_id)
        lista = self.repositorio.listar_fuente(sistema_id)
        pendiente = [f for f in lista if f["estado"] in LISTA_ESTADO_PENDIENTE]
        if pendiente:
            raise SistemaError(f"Revise primero las {len(pendiente)} fuentes pendientes.")
        if not any(f["estado"] == ESTADO_FUENTE_APROBADA for f in lista):
            raise SistemaError("Apruebe al menos una fuente antes de publicar.")
        self.repositorio.actualizar_sistema(sistema_id, estado=ESTADO_SISTEMA_ACTIVO, publicado_en=ahora(),
                                            publicado_por=_quien(usuario))
        return self.obtener(sistema_id)

    # --- Carga inicial -----------------------------------------------------------------------------
    def sembrar_matricula(self) -> None:
        """Base nueva: registra Matrícula Demo con las fuentes ya revisadas del proyecto (publicado)."""
        if self.repositorio.hay_sistema():
            return
        carpeta = self.project_root / "agentes" / "analista" / "fuentes"
        try:
            glosario = json.loads((carpeta / "glosario.json").read_text(encoding="utf-8"))
            estandar = json.loads((carpeta / "estandares.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            logger.warning("sistema_semilla_no_disponible", extra={"event": "sistema_semilla_no_disponible", "error": type(exc).__name__})
            return
        valor_codigo = {p.simbolo: p.valor for p in proponer_fuente(self.project_root / RAIZ_PREDETERMINADA)
                        if p.tipo == TIPO_REGLA} if (self.project_root / RAIZ_PREDETERMINADA).is_dir() else {}
        item = self.repositorio.insertar_sistema({
            "nombre": NOMBRE_SEMILLA, "descripcion": "Estudiantes, cursos, matrícula y notas",
            "repositorio_url": os.environ.get("ASESOR_REPOSITORIO_URL", "").strip() or URL_SEMILLA,
            "rama": os.environ.get("ASESOR_REPOSITORIO_RAMA", "").strip() or "main",
            "estado": ESTADO_SISTEMA_ACTIVO, "publicado_en": ahora(), "publicado_por": "Carga inicial",
            "creado_por": "Carga inicial",
        })
        base = {"sistema_id": item["id"], "estado": ESTADO_FUENTE_APROBADA, "origen": "carga_inicial",
                "confianza": 100, "revisado_por": "Carga inicial", "revisado_en": ahora()}
        lista: list[dict[str, Any]] = []
        for entrada in glosario:
            ruta = re.search(r"web/src/[\w/.-]+", entrada.get("fuente", ""))
            simbolo = re.search(r"\((\w+)", entrada.get("fuente", ""))
            evidencia = f"{ruta.group(0)} · {simbolo.group(1)}" if ruta and simbolo else (ruta.group(0) if ruta else "Glosario")
            termino = entrada["termino"]
            lista.append({**base, "tipo": TIPO_GLOSARIO, "clave": termino.casefold()[:160],
                          # Se compara con el código solo si el término es el nombre del tipo (Estudiante, Curso...).
                          "simbolo": simbolo.group(1) if simbolo and simbolo.group(1).casefold() == termino.replace(" ", "").casefold() else None,
                          "titulo": termino[:1].upper() + termino[1:], "texto": entrada["definicion"],
                          "evidencia": evidencia[:300]})
        for entrada in estandar:
            identificador = entrada["id"]
            texto = re.sub(r"^\[[^\]]+\]\s*", "", entrada["regla"])
            texto = texto[:1].upper() + texto[1:]
            if identificador.startswith("RN-"):
                simbolo = entrada["referencia"].partition(" · ")[2] or None
                lista.append({**base, "tipo": TIPO_REGLA, "clave": identificador, "simbolo": simbolo,
                              "titulo": entrada["titulo"], "texto": texto, "evidencia": entrada["referencia"][:300],
                              "valor": valor_codigo.get(simbolo) if simbolo else None})
            elif identificador.startswith("SIM-"):
                lista.append({**base, "tipo": TIPO_REGLA, "clave": identificador, "simbolo": None,
                              "titulo": entrada["titulo"], "texto": f"Por confirmar con Negocio: {texto}",
                              "evidencia": "No existe en el código"})
            elif identificador.startswith("MODU-"):
                lista.append({**base, "tipo": TIPO_MODULO, "clave": identificador, "simbolo": entrada["referencia"],
                              "titulo": entrada["titulo"], "texto": texto, "evidencia": entrada["referencia"][:300]})
        self.repositorio.insertar_fuente(lista)
