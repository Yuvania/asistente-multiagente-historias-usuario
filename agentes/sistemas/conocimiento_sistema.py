"""Lo que consultan los agentes de cada sistema: glosario, reglas y HU aprobadas, siempre del sistema de la HU.

Todo sale de la base de datos, nunca de archivos preparados a mano:

- **Glosario y reglas:** las fuentes vigentes del sistema (``fuente_sistema``): lo generado del código más lo que
  una persona agregó o corrigió. Lo eliminado no se usa. Lo manual se marca «confirmado por una persona».
- **HU similares:** las HU aprobadas por el Product Owner de ese mismo sistema (``hu_aprobada.sistema_id``).

El filtro por sistema lo aplica el backend (el agente no elige el sistema), así un agente nunca ve reglas ni
HU de otro sistema. La búsqueda es por significado (embeddings de Azure OpenAI). El embedding de cada texto
se calcula una vez y se guarda con la huella del texto (``vector_texto``): si alguien edita un término, el
siguiente uso lo recalcula solo. Sin embeddings configurados (desarrollo local, pruebas) o si fallan, se busca
por palabras y la respuesta lo indica.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from agentes.conocimiento.similitud import Vectorizador, _vectorizar
from agentes.sistemas.repositorio_sistema import ORIGEN_CODIGO, RepositorioSistema

logger = logging.getLogger(__name__)

TIPO_GLOSARIO = "glosario"
TIPO_REGLA = "regla"
SIMILITUD_MINIMA_PREDETERMINADA = 0.30
MAXIMO_HU_COMPARADA = 200
_LOTE_EMBEDDING = 128
_DECIMAL_VECTOR = 5
TIEMPO_EMBEDDING_SEGUNDO = 15.0
_STOPWORD = frozenset(
    "a al algo ante asi bajo como con contra cual cuando de del desde donde durante e el ella en entre era es esa "
    "ese eso esta este esto estos fue ha han hasta hay la las le les lo los mas me mi muy ni no nos o para pero "
    "por que se segun ser si sin sobre son su sus te tiene todo tras un una uno unos y ya".split()
)


def similitud_minima() -> float:
    valor = os.environ.get("CONOCIMIENTO_SIMILITUD_MINIMA", "").strip()
    try:
        return min(max(float(valor), 0.0), 1.0) if valor else SIMILITUD_MINIMA_PREDETERMINADA
    except ValueError:
        logger.warning("CONOCIMIENTO_SIMILITUD_MINIMA no es un número; se usa %.2f.", SIMILITUD_MINIMA_PREDETERMINADA)
        return SIMILITUD_MINIMA_PREDETERMINADA


def palabra(texto: str) -> set[str]:
    """Palabras significativas, sin tildes ni mayúsculas (para la búsqueda por palabras)."""
    normalizado = unicodedata.normalize("NFKD", str(texto or "").casefold())
    sin_tilde = "".join(letra for letra in normalizado if not unicodedata.combining(letra))
    lista = set(re.findall(r"[^\W_]{3,}", sin_tilde)) - _STOPWORD
    # «estudiantes» y «estudiante» cuentan como la misma palabra.
    return {item[:-2] if item.endswith("es") and len(item) > 6 else item[:-1] if item.endswith("s") and len(item) > 4
            else item for item in lista}


def _huella(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _coseno(primero: Sequence[float], segundo: Sequence[float]) -> float:
    producto = sum(a * b for a, b in zip(primero, segundo))
    norma = math.sqrt(sum(a * a for a in primero)) * math.sqrt(sum(b * b for b in segundo))
    return producto / norma if norma else 0.0


@dataclass(slots=True)
class Candidato:
    clave: str  # «fuente:<id>» o «hu:<id>»: identifica su embedding guardado
    texto: str  # lo que se compara con la consulta
    dato: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ResultadoBusqueda:
    lista: list[dict[str, Any]]
    modo: str  # significado | palabras | sin_sistema
    total_sistema: int  # cuántos había en el sistema para comparar


def _historia(valor: Any) -> Mapping[str, Any]:
    if isinstance(valor, Mapping):
        return valor
    try:
        dato = json.loads(valor or "{}")
    except (TypeError, ValueError):
        logger.info("conocimiento_sistema_historia_ilegible")
        return {}
    return dato if isinstance(dato, Mapping) else {}


def _lista_json(valor: Any) -> list[Any]:
    if isinstance(valor, list):
        return valor
    try:
        dato = json.loads(valor or "[]")
    except (TypeError, ValueError):
        logger.info("conocimiento_sistema_lista_ilegible")
        return []
    return dato if isinstance(dato, list) else []


class ConocimientoSistemaService:
    """Busca en el glosario, las reglas y las HU aprobadas de un sistema (solo lectura salvo los embeddings)."""

    def __init__(
        self,
        repositorio: RepositorioSistema,
        listar_hu: Callable[[str, int], list[dict[str, Any]]] | None = None,
        *,
        vectorizador_factory: Callable[[], Vectorizador | None] | None = None,
    ) -> None:
        self.repositorio = repositorio
        self._listar_hu = listar_hu
        if vectorizador_factory is None:
            from agentes.conocimiento.proveedor import crear_vectorizador

            vectorizador_factory = crear_vectorizador
        self._vectorizador_factory = vectorizador_factory

    # --- Consultas ---------------------------------------------------------------------------------
    def buscar_fuente(self, sistema_id: str, tipo: str, consulta: str, limite: int = 5) -> ResultadoBusqueda:
        if not sistema_id:
            return ResultadoBusqueda([], "sin_sistema", 0)
        lista = [Candidato(
            clave=f"fuente:{fila['id']}",
            texto=f"{fila['titulo']}. {fila['texto']}",
            dato={**fila, "confirmado_por_persona": fila["origen"] != ORIGEN_CODIGO},
        ) for fila in self.repositorio.fuente_vigente(sistema_id, (tipo,))]
        return self._buscar(lista, consulta, limite, evento={"sistema_id": sistema_id, "tipo": tipo})

    def buscar_hu(self, sistema_id: str, consulta: str, limite: int = 5, *, excluir: Iterable[str] = ()) -> ResultadoBusqueda:
        if not sistema_id or self._listar_hu is None:
            return ResultadoBusqueda([], "sin_sistema", 0)
        from agentes.analista.memory.repositorio import detect_personal_data

        excluido = {str(item) for item in excluir if item}
        lista: list[Candidato] = []
        for hu in self._listar_hu(sistema_id, MAXIMO_HU_COMPARADA):
            if str(hu.get("id")) in excluido:
                continue
            if detect_personal_data(json.dumps(hu, ensure_ascii=False, default=str)):
                continue  # una HU con datos personales nunca se usa como ejemplo
            historia = _historia(hu.get("historia"))
            quiero = str(historia.get("iWant") or "")
            texto = " ".join(parte for parte in (
                str(hu.get("titulo") or ""), str(hu.get("requerimiento") or ""), f"Quiero {quiero}" if quiero else "",
            ) if parte).strip()[:4000]
            if not texto:
                continue
            lista.append(Candidato(clave=f"hu:{hu['id']}", texto=texto, dato={**hu, "historia": historia}))
        return self._buscar(lista, consulta, limite, evento={"sistema_id": sistema_id, "tipo": "hu_aprobada"})

    # --- Búsqueda ----------------------------------------------------------------------------------
    def _buscar(self, lista: list[Candidato], consulta: str, limite: int, *, evento: dict[str, Any]) -> ResultadoBusqueda:
        consulta = (consulta or "").strip()[:4000]
        if not lista or not consulta:
            self._registrar(evento, "palabras", len(lista), [])
            return ResultadoBusqueda([], "palabras", len(lista))
        puntaje = self._por_significado(lista, consulta)
        modo = "significado"
        if puntaje is None:
            puntaje = self._por_palabra(lista, consulta)
            modo = "palabras"
            minimo = 1e-9
        else:
            minimo = similitud_minima()
        orden = sorted(range(len(lista)), key=lambda indice: puntaje[indice], reverse=True)
        elegido = [
            {**lista[indice].dato, "similitud": round(min(max(puntaje[indice], 0.0), 1.0), 3)}
            for indice in orden if puntaje[indice] >= minimo
        ][:limite]
        self._registrar(evento, modo, len(lista), elegido)
        return ResultadoBusqueda(elegido, modo, len(lista))

    @staticmethod
    def _por_palabra(lista: list[Candidato], consulta: str) -> list[float]:
        buscada = palabra(consulta)
        if not buscada:
            return [0.0] * len(lista)
        return [len(buscada & palabra(candidato.texto)) / len(buscada) for candidato in lista]

    def _por_significado(self, lista: list[Candidato], consulta: str) -> list[float] | None:
        vectorizador = self._vectorizador_factory()
        if vectorizador is None:
            return None
        guardado = self.repositorio.leer_vector([candidato.clave for candidato in lista])
        vector: dict[str, list[float]] = {}
        faltante: list[Candidato] = []
        for candidato in lista:
            previo = guardado.get(candidato.clave)
            if previo is not None and previo[0] == _huella(candidato.texto):
                try:
                    vector[candidato.clave] = json.loads(previo[1])
                    continue
                except ValueError:
                    logger.info("vector_guardado_ilegible")
            faltante.append(candidato)
        # La consulta va en la misma llamada que el primer lote de textos nuevos (o sola si no hay).
        primero = faltante[:_LOTE_EMBEDDING - 1]
        calculado = _vectorizar([consulta, *[c.texto for c in primero]], vectorizador, TIEMPO_EMBEDDING_SEGUNDO)
        if calculado is None:
            return None
        vector_consulta, nuevo = calculado[0], list(zip(primero, calculado[1:]))
        for inicio in range(len(primero), len(faltante), _LOTE_EMBEDDING):
            lote = faltante[inicio:inicio + _LOTE_EMBEDDING]
            resultado = _vectorizar([c.texto for c in lote], vectorizador, TIEMPO_EMBEDDING_SEGUNDO)
            if resultado is None:
                return None
            nuevo.extend(zip(lote, resultado))
        if nuevo:
            try:
                self.repositorio.guardar_vector([
                    (c.clave, _huella(c.texto), json.dumps([round(x, _DECIMAL_VECTOR) for x in v]))
                    for c, v in nuevo])
            except Exception as exc:  # Guardar es una optimización: si falla, se calcula de nuevo la próxima vez.
                logger.warning("vector_no_guardado", extra={"event": "vector_no_guardado", "error": type(exc).__name__})
            vector.update({c.clave: list(v) for c, v in nuevo})
        return [_coseno(vector_consulta, vector[candidato.clave]) for candidato in lista]

    @staticmethod
    def _registrar(evento: dict[str, Any], modo: str, comparado: int, elegido: list[dict[str, Any]]) -> None:
        """Sin contenido: qué sistema, qué tipo, cuántos había, cuántos se usaron y de qué origen."""
        manual = sum(1 for item in elegido if item.get("confirmado_por_persona"))
        logger.info("conocimiento_sistema_consultado", extra={
            "event": "conocimiento_sistema_consultado", **evento, "modo": modo, "comparados": comparado,
            "encontrados": len(elegido), "manuales": manual,
        })


def resumen_hu(hu: Mapping[str, Any]) -> tuple[str, list[str]]:
    """Resumen de una HU aprobada y sus aclaraciones (lo que ve el agente como HU similar)."""
    historia = _historia(hu.get("historia"))
    resumen = (f"HU aprobada por el Product Owner. Como {historia.get('asA', '')}, quiero {historia.get('iWant', '')}, "
               f"para {historia.get('soThat', '')}")[:1000]
    aclaraciones = [
        f"{item.get('pregunta', '')} → {item.get('respuesta', '')}"[:400]
        for item in _lista_json(hu.get("aclaraciones"))[:5] if isinstance(item, Mapping)
    ]
    return resumen, aclaraciones


_SERVICIO: ConocimientoSistemaService | None = None


def establecer_conocimiento_sistema(servicio: ConocimientoSistemaService | None) -> None:
    """Pruebas y diagnóstico: reemplaza el buscador que usan las herramientas MCP."""
    global _SERVICIO
    _SERVICIO = servicio


def obtener_conocimiento_sistema() -> ConocimientoSistemaService:
    """El buscador de los servidores MCP: lee la misma base que el backend (``DATABASE_URL``), sin crear tablas."""
    global _SERVICIO
    if _SERVICIO is None:
        from agentes.analista.memory.repositorio import RepositorioHU

        repositorio_hu = RepositorioHU(crear_esquema=False)
        _SERVICIO = ConocimientoSistemaService(
            RepositorioSistema(repositorio_hu.motor, preparar=False),
            lambda sistema_id, limite: repositorio_hu.listar_hu_para_comparar(limite, sistema_id),
        )
    return _SERVICIO
