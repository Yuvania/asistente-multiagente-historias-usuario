"""Conocimiento en Azure: AI Search (Foundry IQ) para guardar y buscar, Azure OpenAI para los embeddings.

Ofrece la forma que esperan la ingesta, la sincronización y el recuperador (la misma del primer almacén
vectorial, Pinecone, que este servicio reemplazó):

- ``validate_index`` / ``create_index_if_missing``: revisa o crea el índice.
- ``create_vector_store(namespace)``: ``add_documents`` y ``similarity_search_with_score`` (búsqueda híbrida:
  palabras más significado).
- ``get_vector_index()``: ``query``, ``delete``, ``list``, ``fetch`` y ``describe_index_stats`` con la forma de
  respuesta de un índice vectorial.

AI Search no tiene namespaces: cada documento lleva el campo ``namespace`` y toda consulta filtra por él. Las
llamadas usan la API REST con ``httpx`` (sin SDK adicional). Las claves solo se leen del entorno.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
import time
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import httpx
from langchain_core.documents import Document

from .sources import validate_namespace

logger = logging.getLogger(__name__)

VERSION_API_BUSQUEDA = "2024-07-01"
VERSION_API_OPENAI = "2024-10-21"
TIEMPO_ESPERA_SEGUNDOS = 20.0
TAMANO_LOTE_EMBEDDING = 16
INTENTOS_LIMITE = 5
ESPERA_MAXIMA_SEGUNDOS = 30.0
TAMANO_LOTE_DOCUMENTO = 100
TAMANO_PAGINA_BUSQUEDA = 1000
CAMPO_FILTRABLE = ("namespace", "source_id", "source_ref", "source_kind", "approval_status")
_PATRON_NOMBRE_INDICE = re.compile(r"^[a-z0-9][a-z0-9-]{1,126}$")
# Relevancia mínima (similitud coseno con text-embedding-3-small) para que un resultado cuente. Sin este piso, la
# búsqueda siempre devuelve los k más parecidos aunque nada tenga que ver (un requerimiento de cafetería recibía
# 10 resultados de matrícula). 0 lo desactiva. Se calibra con las trazas («busqueda_relevancia»).
SIMILITUD_MINIMA_PREDETERMINADA = 0.30


def similitud_minima() -> float:
    valor = os.environ.get("CONOCIMIENTO_SIMILITUD_MINIMA", "").strip()
    try:
        return min(max(float(valor), 0.0), 1.0) if valor else SIMILITUD_MINIMA_PREDETERMINADA
    except ValueError:
        logger.warning("similitud_minima_invalida", extra={"event": "similitud_minima_invalida"})
        return SIMILITUD_MINIMA_PREDETERMINADA


def coseno_desde_puntaje(puntaje: float) -> float:
    """Azure entrega en una búsqueda vectorial 1 / (1 + distancia coseno); esto devuelve la similitud coseno."""
    if puntaje <= 0:
        return -1.0
    return 1.0 - (1.0 - puntaje) / puntaje


class ConocimientoAzureError(RuntimeError):
    """Error saneado: solo un código y un mensaje genérico, nunca la respuesta del servicio."""

    def __init__(self, code: str, message: str = "No fue posible completar la operación de conocimiento en Azure.") -> None:
        super().__init__(message)
        self.code = code


def _error_desde_estado(estado: int, servicio: str) -> ConocimientoAzureError:
    if estado in (401, 403):
        return ConocimientoAzureError(f"{servicio}_AUTENTICACION_FALLIDA", "Azure rechazó la clave configurada.")
    if estado == 404:
        return ConocimientoAzureError(f"{servicio}_NO_ENCONTRADO", "Azure no encontró el recurso configurado.")
    if estado == 429:
        return ConocimientoAzureError(f"{servicio}_LIMITE_SOLICITUDES", "Azure limitó la cantidad de solicitudes.")
    return ConocimientoAzureError(f"{servicio}_NO_DISPONIBLE", "El servicio de Azure no respondió correctamente.")


@dataclass(frozen=True)
class ConfiguracionAzure:
    """Valores del entorno. Las claves no aparecen en ``repr``."""

    endpoint_busqueda: str = ""
    clave_busqueda: str | None = field(default=None, repr=False)
    nombre_indice: str = "historias-usuario"
    endpoint_openai: str = ""
    clave_openai: str | None = field(default=None, repr=False)
    despliegue_embedding: str = "text-embedding-3-small"
    dimension: int = 1024
    version_api_openai: str = VERSION_API_OPENAI

    @classmethod
    def desde_entorno(cls) -> "ConfiguracionAzure":
        valor_dimension = os.environ.get("AZURE_OPENAI_EMBEDDING_DIMENSION", "1024").strip() or "1024"
        try:
            dimension = int(valor_dimension)
        except ValueError:
            raise ConocimientoAzureError("AZURE_CONFIGURACION_INVALIDA", "La dimensión de embeddings no es válida.") from None
        return cls(
            endpoint_busqueda=os.environ.get("AZURE_SEARCH_ENDPOINT", "").strip().rstrip("/"),
            clave_busqueda=os.environ.get("AZURE_SEARCH_API_KEY", "").strip() or None,
            nombre_indice=os.environ.get("AZURE_SEARCH_INDEX", "historias-usuario").strip() or "historias-usuario",
            endpoint_openai=os.environ.get("AZURE_OPENAI_ENDPOINT", "").strip().rstrip("/"),
            clave_openai=os.environ.get("AZURE_OPENAI_API_KEY", "").strip() or None,
            despliegue_embedding=os.environ.get("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-small").strip()
            or "text-embedding-3-small",
            dimension=dimension,
            version_api_openai=os.environ.get("AZURE_OPENAI_API_VERSION", VERSION_API_OPENAI).strip() or VERSION_API_OPENAI,
        )

    @property
    def completa(self) -> bool:
        return bool(self.endpoint_busqueda and self.clave_busqueda and self.endpoint_openai and self.clave_openai)

    def validar(self) -> None:
        if not self.completa:
            raise ConocimientoAzureError("AZURE_CREDENCIALES_FALTANTES", "Azure no está configurado en el entorno del backend.")
        if not self.endpoint_busqueda.startswith("https://") or not self.endpoint_openai.startswith("https://"):
            raise ConocimientoAzureError("AZURE_CONFIGURACION_INVALIDA", "Los endpoints de Azure deben usar https.")
        if not _PATRON_NOMBRE_INDICE.match(self.nombre_indice):
            raise ConocimientoAzureError("AZURE_CONFIGURACION_INVALIDA", "El nombre del índice no es válido.")
        if not 256 <= self.dimension <= 3072:
            raise ConocimientoAzureError("AZURE_CONFIGURACION_INVALIDA", "La dimensión de embeddings no es válida.")


def _espera(respuesta: httpx.Response, intento: int) -> float:
    """Lo que pide Azure (retry-after-ms o retry-after); si no lo dice, espera creciente. Máximo 30 s."""
    try:
        if respuesta.headers.get("retry-after-ms"):
            return min(float(respuesta.headers["retry-after-ms"]) / 1000.0, ESPERA_MAXIMA_SEGUNDOS)
        if respuesta.headers.get("retry-after"):
            return min(float(respuesta.headers["retry-after"]), ESPERA_MAXIMA_SEGUNDOS)
    except ValueError:
        logger.info("azure_espera_no_numerica", extra={"event": "azure_espera_no_numerica"})
    return min(2.0 ** intento, ESPERA_MAXIMA_SEGUNDOS)


def _enviar(cliente: httpx.Client, metodo: str, url: str, servicio: str, **opcion: Any) -> httpx.Response:
    """Una solicitud; si Azure limita (429) o no está disponible (503), espera lo que pide y reintenta (hasta 5 veces).

    Azure OpenAI mide el límite de tokens por minuto también en ventanas cortas: al cargar todo el conocimiento de una
    vez es normal recibir 429, y la carga debe esperar en lugar de fallar.
    """
    for intento in range(INTENTOS_LIMITE):
        try:
            respuesta = cliente.request(metodo, url, **opcion)
        except httpx.TimeoutException:
            raise ConocimientoAzureError(f"{servicio}_TIEMPO_AGOTADO", "Azure tardó demasiado en responder.") from None
        except httpx.HTTPError as exc:
            logger.warning("azure_conexion_fallida", extra={"event": "azure_conexion_fallida", "servicio": servicio, "error": type(exc).__name__})
            raise ConocimientoAzureError(f"{servicio}_NO_DISPONIBLE", "No fue posible conectar con Azure.") from None
        if respuesta.status_code in (429, 503) and intento < INTENTOS_LIMITE - 1:
            logger.info("azure_limite_espera", extra={"event": "azure_limite_espera", "error_code": f"{servicio}_LIMITE_SOLICITUDES"})
            time.sleep(max(_espera(respuesta, intento), 0.0))
            continue
        return respuesta
    return respuesta


class EmbeddingAzureService:
    """Convierte textos en vectores con el despliegue de embeddings de Azure OpenAI."""

    def __init__(self, configuracion: ConfiguracionAzure, *, cliente: httpx.Client | None = None) -> None:
        self.configuracion = configuracion
        self._cliente = cliente

    def _http(self) -> httpx.Client:
        if self._cliente is None:
            self._cliente = httpx.Client(timeout=TIEMPO_ESPERA_SEGUNDOS)
        return self._cliente

    def vectorizar(self, lista_texto: Sequence[str]) -> list[list[float]]:
        configuracion = self.configuracion
        url = (
            f"{configuracion.endpoint_openai}/openai/deployments/{configuracion.despliegue_embedding}/embeddings"
            f"?api-version={configuracion.version_api_openai}"
        )
        salida: list[list[float]] = []
        for inicio in range(0, len(lista_texto), TAMANO_LOTE_EMBEDDING):
            lote = [texto if texto.strip() else " " for texto in lista_texto[inicio:inicio + TAMANO_LOTE_EMBEDDING]]
            respuesta = _enviar(
                self._http(), "POST", url, "AZURE_OPENAI",
                headers={"api-key": configuracion.clave_openai or ""},
                json={"input": lote, "dimensions": configuracion.dimension},
            )
            if respuesta.status_code != 200:
                raise _error_desde_estado(respuesta.status_code, "AZURE_OPENAI")
            datos = sorted(respuesta.json().get("data", []), key=lambda item: item.get("index", 0))
            if len(datos) != len(lote):
                raise ConocimientoAzureError("AZURE_OPENAI_RESPUESTA_INVALIDA", "Azure devolvió una cantidad distinta de vectores.")
            for item in datos:
                vector = item.get("embedding")
                if not isinstance(vector, list) or len(vector) != configuracion.dimension:
                    raise ConocimientoAzureError("AZURE_OPENAI_RESPUESTA_INVALIDA", "Azure devolvió un vector con otra dimensión.")
                salida.append([float(valor) for valor in vector])
        return salida

    # Compatibilidad con la interfaz de embeddings de LangChain.
    def embed_documents(self, lista_texto: list[str]) -> list[list[float]]:
        return self.vectorizar(lista_texto)

    def embed_query(self, texto: str) -> list[float]:
        return self.vectorizar([texto])[0]


def clave_documento(identificador: str) -> str:
    """AI Search solo acepta letras, dígitos, ``_``, ``-`` y ``=`` en la clave: se codifica en base64 url."""
    return base64.urlsafe_b64encode(identificador.encode("utf-8")).decode("ascii").rstrip("=")


def _literal(valor: Any) -> str:
    return "'" + str(valor).replace("'", "''") + "'"


def filtro_odata(namespace: str, filtro: Mapping[str, Any] | None = None) -> str:
    """Traduce el filtro de metadatos (``{"campo": {"$eq": v}}`` o ``{"campo": v}``) a OData."""
    lista_condicion = [f"namespace eq {_literal(validate_namespace(namespace))}"]
    for campo, condicion in (filtro or {}).items():
        if campo not in CAMPO_FILTRABLE:
            raise ConocimientoAzureError("AZURE_FILTRO_NO_PERMITIDO", "El filtro usa un campo no permitido.")
        if isinstance(condicion, Mapping):
            if set(condicion) == {"$eq"}:
                lista_condicion.append(f"{campo} eq {_literal(condicion['$eq'])}")
            elif set(condicion) == {"$in"}:
                lista_valor = [str(valor) for valor in condicion["$in"]]
                if any("|" in valor for valor in lista_valor):
                    raise ConocimientoAzureError("AZURE_FILTRO_NO_PERMITIDO", "El filtro contiene un valor no permitido.")
                lista_condicion.append(f"search.in({campo}, {_literal('|'.join(lista_valor))}, '|')")
            else:
                raise ConocimientoAzureError("AZURE_FILTRO_NO_PERMITIDO", "El filtro usa un operador no permitido.")
        else:
            lista_condicion.append(f"{campo} eq {_literal(condicion)}")
    return " and ".join(lista_condicion)


def _documento_desde_resultado(resultado: Mapping[str, Any]) -> Document:
    try:
        metadata = json.loads(resultado.get("metadatos") or "{}")
    except (TypeError, ValueError):
        metadata = {}
    return Document(
        page_content=str(resultado.get("contenido") or ""),
        id=resultado.get("id_documento"),
        metadata=metadata if isinstance(metadata, dict) else {},
    )


class ConocimientoAzureService:
    """Cliente del índice de conocimiento en Azure AI Search; no crea recursos al construirse."""

    backend = "azure"

    def __init__(
        self,
        configuracion: ConfiguracionAzure | None = None,
        *,
        cliente: httpx.Client | None = None,
        embedding: EmbeddingAzureService | None = None,
    ) -> None:
        self.configuracion = configuracion or ConfiguracionAzure.desde_entorno()
        self.configuracion.validar()
        self._cliente = cliente
        self.embedding = embedding or EmbeddingAzureService(self.configuracion, cliente=cliente)

    # --- HTTP ---------------------------------------------------------------
    def _http(self) -> httpx.Client:
        if self._cliente is None:
            self._cliente = httpx.Client(timeout=TIEMPO_ESPERA_SEGUNDOS)
        return self._cliente

    def _url(self, ruta: str) -> str:
        return f"{self.configuracion.endpoint_busqueda}{ruta}?api-version={VERSION_API_BUSQUEDA}"

    def _solicitar(self, metodo: str, ruta: str, *, cuerpo: Any = None, aceptar: Iterable[int] = (200,)) -> httpx.Response:
        respuesta = _enviar(
            self._http(), metodo, self._url(ruta), "AZURE_SEARCH",
            headers={"api-key": self.configuracion.clave_busqueda or ""},
            json=cuerpo,
        )
        if respuesta.status_code not in set(aceptar):
            raise _error_desde_estado(respuesta.status_code, "AZURE_SEARCH")
        return respuesta

    # --- Índice -------------------------------------------------------------
    def definicion_indice(self) -> dict[str, Any]:
        texto = {"type": "Edm.String", "filterable": True, "facetable": False, "searchable": False, "retrievable": True}
        return {
            "name": self.configuracion.nombre_indice,
            "fields": [
                {"name": "id", "type": "Edm.String", "key": True, "filterable": True, "sortable": True},
                {"name": "id_documento", **texto},
                {"name": "namespace", **texto, "facetable": True},
                *({"name": campo, **texto} for campo in CAMPO_FILTRABLE if campo != "namespace"),
                {"name": "contenido", "type": "Edm.String", "searchable": True, "analyzer": "es.microsoft"},
                {"name": "metadatos", "type": "Edm.String", "searchable": False, "filterable": False},
                {
                    "name": "vector", "type": "Collection(Edm.Single)", "searchable": True, "retrievable": False,
                    "stored": False, "dimensions": self.configuracion.dimension, "vectorSearchProfile": "perfil-vector",
                },
            ],
            "vectorSearch": {
                "algorithms": [{"name": "hnsw-coseno", "kind": "hnsw", "hnswParameters": {"metric": "cosine"}}],
                "profiles": [{"name": "perfil-vector", "algorithm": "hnsw-coseno"}],
            },
        }

    def validate_index(self) -> Mapping[str, Any]:
        """Revisa que el índice exista y tenga la dimensión configurada. Nunca lo crea ni lo cambia."""
        respuesta = self._solicitar("GET", f"/indexes/{self.configuracion.nombre_indice}", aceptar=(200, 404))
        if respuesta.status_code == 404:
            raise ConocimientoAzureError("AZURE_SEARCH_INDICE_NO_ENCONTRADO", "El índice de Azure AI Search no existe.")
        descripcion = respuesta.json()
        campo_vector = next((campo for campo in descripcion.get("fields", []) if campo.get("name") == "vector"), None)
        campo_namespace = next((campo for campo in descripcion.get("fields", []) if campo.get("name") == "namespace"), None)
        if campo_vector is None or campo_vector.get("dimensions") != self.configuracion.dimension or campo_namespace is None:
            raise ConocimientoAzureError(
                "AZURE_SEARCH_INDICE_INCOMPATIBLE", "El índice existente no coincide con la configuración (dimensión o campos).")
        return descripcion

    def create_index_if_missing(self) -> Mapping[str, Any]:
        """Crea el índice solo si falta; si existe, lo valida y no lo toca."""
        try:
            return self.validate_index()
        except ConocimientoAzureError as exc:
            if exc.code != "AZURE_SEARCH_INDICE_NO_ENCONTRADO":
                raise
        self._solicitar("PUT", f"/indexes/{self.configuracion.nombre_indice}", cuerpo=self.definicion_indice(), aceptar=(200, 201))
        logger.info("azure_indice_creado", extra={"event": "azure_indice_creado"})
        return self.validate_index()

    def create_vector_store(self, *, namespace: str) -> "AlmacenAzure":
        self.validate_index()
        return AlmacenAzure(self, validate_namespace(namespace))

    def get_vector_index(self) -> "IndiceAzure":
        self.validate_index()
        return IndiceAzure(self)

    # --- Operaciones de documentos -------------------------------------------
    def subir(self, lista_accion: list[dict[str, Any]]) -> None:
        for inicio in range(0, len(lista_accion), TAMANO_LOTE_DOCUMENTO):
            lote = lista_accion[inicio:inicio + TAMANO_LOTE_DOCUMENTO]
            respuesta = self._solicitar(
                "POST", f"/indexes/{self.configuracion.nombre_indice}/docs/index", cuerpo={"value": lote}, aceptar=(200, 207))
            fallido = [item for item in respuesta.json().get("value", []) if not item.get("status")]
            if fallido:
                raise ConocimientoAzureError("AZURE_SEARCH_ESCRITURA_PARCIAL", "Azure no guardó todos los documentos.")

    def buscar(self, cuerpo: Mapping[str, Any]) -> list[Mapping[str, Any]]:
        respuesta = self._solicitar("POST", f"/indexes/{self.configuracion.nombre_indice}/docs/search", cuerpo=dict(cuerpo))
        return list(respuesta.json().get("value", []))

    def buscar_todo(self, filtro: str, *, seleccion: str, maximo: int) -> list[Mapping[str, Any]]:
        """Recorre resultados por páginas (solo filtro, sin texto ni vector)."""
        salida: list[Mapping[str, Any]] = []
        while len(salida) < maximo:
            tamano = min(TAMANO_PAGINA_BUSQUEDA, maximo - len(salida))
            pagina = self.buscar({
                "search": "*", "filter": filtro, "select": seleccion, "top": tamano, "skip": len(salida),
                "orderby": "id asc",
            })
            salida.extend(pagina)
            if len(pagina) < tamano:
                break
        return salida


class AlmacenAzure:
    """Equivalente al vector store de LangChain, limitado a un namespace."""

    def __init__(self, servicio: ConocimientoAzureService, namespace: str) -> None:
        self._servicio = servicio
        self.namespace = namespace

    def add_documents(self, lista_documento: list[Document], ids: list[str] | None = None) -> list[str]:
        lista_id = list(ids) if ids is not None else [str(documento.id) for documento in lista_documento]
        if len(lista_id) != len(lista_documento) or any(not identificador for identificador in lista_id):
            raise ConocimientoAzureError("AZURE_DOCUMENTO_INVALIDO", "Cada documento necesita un identificador.")
        lista_vector = self._servicio.embedding.vectorizar([documento.page_content for documento in lista_documento])
        lista_accion: list[dict[str, Any]] = []
        for identificador, documento, vector in zip(lista_id, lista_documento, lista_vector):
            metadata = dict(documento.metadata)
            if metadata.get("namespace", self.namespace) != self.namespace:
                raise ConocimientoAzureError("AZURE_DOCUMENTO_INVALIDO", "El documento no pertenece al namespace.")
            accion = {
                "@search.action": "mergeOrUpload",
                "id": clave_documento(identificador),
                "id_documento": identificador,
                "namespace": self.namespace,
                "contenido": documento.page_content,
                "metadatos": json.dumps(metadata, ensure_ascii=False, sort_keys=True),
                "vector": vector,
            }
            for campo in CAMPO_FILTRABLE:
                if campo != "namespace":
                    valor = metadata.get(campo)
                    accion[campo] = None if valor is None else str(valor)
            lista_accion.append(accion)
        self._servicio.subir(lista_accion)
        return lista_id

    def similarity_search_with_score(
        self, query: str, k: int = 5, filter: Mapping[str, Any] | None = None,  # noqa: A002 - mismo nombre que LangChain
    ) -> list[tuple[Document, float]]:
        """Búsqueda híbrida: texto (BM25) y vector, combinados por Azure (RRF), solo con resultados relevantes.

        El puntaje híbrido (RRF) solo ordena: no dice si un resultado tiene que ver. Por eso una segunda consulta,
        solo vectorial, da la similitud coseno de cada documento y se descartan los que no llegan al mínimo. El
        puntaje que se devuelve es esa similitud. Si la consulta vectorial falla, se devuelve la híbrida tal cual.
        """
        vector = self._servicio.embedding.vectorizar([query])[0]
        filtro = filtro_odata(self.namespace, filter)
        lista_resultado = self._servicio.buscar({
            "search": query,
            "searchFields": "contenido",
            "vectorQueries": [{"kind": "vector", "vector": vector, "fields": "vector", "k": k}],
            "filter": filtro,
            "select": "id_documento,contenido,metadatos",
            "top": k,
        })
        minimo = similitud_minima()
        if minimo <= 0 or not lista_resultado:
            return [(_documento_desde_resultado(resultado), float(resultado.get("@search.score", 0.0)))
                    for resultado in lista_resultado]
        try:
            similitud = self._similitud_vectorial(vector, filtro, max(k * 2, 10))
        except ConocimientoAzureError as exc:
            logger.warning("busqueda_relevancia_no_disponible", extra={
                "event": "busqueda_relevancia_no_disponible", "error_code": exc.code})
            return [(_documento_desde_resultado(resultado), float(resultado.get("@search.score", 0.0)))
                    for resultado in lista_resultado]
        salida = [
            (_documento_desde_resultado(resultado), similitud[resultado.get("id_documento")])
            for resultado in lista_resultado
            if similitud.get(resultado.get("id_documento"), -1.0) >= minimo
        ]
        logger.info("busqueda_relevancia", extra={
            "event": "busqueda_relevancia", "namespace": self.namespace, "minimo": minimo,
            "recibidos": len(lista_resultado), "relevantes": len(salida),
            "mejor": round(max(similitud.values(), default=-1.0), 3),
        })
        return salida

    def _similitud_vectorial(self, vector: Any, filtro: str, k: int) -> dict[Any, float]:
        """Similitud coseno de los documentos más cercanos al vector (por id de documento)."""
        lista = self._servicio.buscar({
            "vectorQueries": [{"kind": "vector", "vector": vector, "fields": "vector", "k": k}],
            "filter": filtro, "select": "id_documento", "top": k,
        })
        return {item.get("id_documento"): coseno_desde_puntaje(float(item.get("@search.score", 0.0))) for item in lista}


class IndiceAzure:
    """Operaciones de mantenimiento con la forma de respuesta de un índice vectorial."""

    def __init__(self, servicio: ConocimientoAzureService) -> None:
        self._servicio = servicio

    def query(
        self, *, vector: Any = None, namespace: str, top_k: int, filter: Mapping[str, Any] | None = None,  # noqa: A002
        include_metadata: bool = True,
    ) -> dict[str, list[dict[str, Any]]]:
        """Consulta solo por filtro (el vector se ignora: aquí se usa para reconciliar)."""
        del vector, include_metadata
        lista_resultado = self._servicio.buscar_todo(
            filtro_odata(namespace, filter), seleccion="id_documento,metadatos", maximo=top_k)
        return {"matches": [
            {"id": resultado.get("id_documento"), "metadata": _documento_desde_resultado(resultado).metadata}
            for resultado in lista_resultado
        ]}

    def delete(self, *, ids: Iterable[str], namespace: str) -> None:
        validate_namespace(namespace)
        lista_accion = [{"@search.action": "delete", "id": clave_documento(identificador)} for identificador in ids]
        if lista_accion:
            self._servicio.subir(lista_accion)

    def list(self, *, namespace: str) -> list[str]:  # noqa: A003 - nombre del contrato del índice
        lista_resultado = self._servicio.buscar_todo(filtro_odata(namespace), seleccion="id_documento", maximo=100_000)
        return sorted(str(resultado["id_documento"]) for resultado in lista_resultado if resultado.get("id_documento"))

    def fetch(self, *, ids: Sequence[str], namespace: str) -> dict[str, dict[str, Any]]:
        lista_id = [str(identificador) for identificador in ids]
        if not lista_id:
            return {"vectors": {}}
        if any("|" in identificador for identificador in lista_id):
            raise ConocimientoAzureError("AZURE_DOCUMENTO_INVALIDO", "El identificador contiene un carácter no permitido.")
        filtro = f"{filtro_odata(namespace)} and search.in(id_documento, {_literal('|'.join(lista_id))}, '|')"
        lista_resultado = self._servicio.buscar_todo(filtro, seleccion="id_documento,metadatos", maximo=len(lista_id))
        return {"vectors": {
            str(resultado["id_documento"]): {"id": resultado["id_documento"], "metadata": _documento_desde_resultado(resultado).metadata}
            for resultado in lista_resultado if resultado.get("id_documento")
        }}

    def describe_index_stats(self) -> dict[str, dict[str, dict[str, int]]]:
        respuesta = self._servicio._solicitar(
            "POST", f"/indexes/{self._servicio.configuracion.nombre_indice}/docs/search",
            cuerpo={"search": "*", "top": 0, "facets": ["namespace,count:50"]})
        faceta = respuesta.json().get("@search.facets", {}).get("namespace", [])
        return {"namespaces": {str(item.get("value")): {"vector_count": int(item.get("count", 0))} for item in faceta}}
