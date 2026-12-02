"""Conocimiento en Azure (AI Search + Azure OpenAI) con un servidor falso: sin red."""
from __future__ import annotations

import hashlib
import json

import httpx
import pytest
from langchain_core.documents import Document

from agentes.conocimiento import proveedor
from agentes.conocimiento.azure_service import (
    ConfiguracionAzure,
    ConocimientoAzureError,
    ConocimientoAzureService,
    clave_documento,
    filtro_odata,
)
from agentes.conocimiento.ingesta import run_ingestion
from agentes.conocimiento.retrieval import KnowledgeRetriever
from agentes.conocimiento.sincronizacion import SincronizadorConocimiento

DIMENSION = 256


def _configuracion() -> ConfiguracionAzure:
    return ConfiguracionAzure(
        endpoint_busqueda="https://buscador.search.windows.net", clave_busqueda="clave-busqueda",
        endpoint_openai="https://modelos.openai.azure.com", clave_openai="clave-openai", dimension=DIMENSION,
    )


class AzureFalso:
    """Imita las rutas REST que usa el servicio y guarda los documentos en memoria."""

    def __init__(self, *, indice_existe: bool = True, dimension: int = DIMENSION) -> None:
        self.indice: dict | None = None
        if indice_existe:
            self.indice = {"name": "historias-usuario", "fields": [
                {"name": "namespace"}, {"name": "vector", "dimensions": dimension}]}
        self.documento: dict[str, dict] = {}
        self.solicitud: list[tuple[str, str, dict | None]] = []
        # Puntaje de la consulta solo vectorial por id de documento (Azure: 1 / (1 + distancia coseno)).
        self.puntaje_vector: dict[str, float] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        cuerpo = json.loads(request.content) if request.content else None
        self.solicitud.append((request.method, request.url.path, cuerpo))
        assert request.headers.get("api-key")
        ruta = request.url.path
        if ruta.endswith("/embeddings"):
            assert request.headers["api-key"] == "clave-openai"
            assert cuerpo["dimensions"] == DIMENSION
            return httpx.Response(200, json={"data": [
                {"index": posicion, "embedding": [float(len(texto) % 7 + 1)] * DIMENSION}
                for posicion, texto in enumerate(cuerpo["input"])]})
        assert request.headers["api-key"] == "clave-busqueda"
        if ruta == "/indexes/historias-usuario" and request.method == "GET":
            return httpx.Response(200, json=self.indice) if self.indice else httpx.Response(404, json={})
        if ruta == "/indexes/historias-usuario" and request.method == "PUT":
            self.indice = cuerpo
            return httpx.Response(201, json=cuerpo)
        if ruta.endswith("/docs/index"):
            for accion in cuerpo["value"]:
                if accion["@search.action"] == "delete":
                    self.documento.pop(accion["id"], None)
                else:
                    self.documento[accion["id"]] = accion
            return httpx.Response(200, json={"value": [{"key": item["id"], "status": True} for item in cuerpo["value"]]})
        if ruta.endswith("/docs/search"):
            return httpx.Response(200, json=self._buscar(cuerpo))
        return httpx.Response(500, json={})

    def _buscar(self, cuerpo: dict) -> dict:
        lista = list(self.documento.values())
        filtro = cuerpo.get("filter", "")
        if "namespace eq '" in filtro:
            namespace = filtro.split("namespace eq '")[1].split("'")[0]
            lista = [item for item in lista if item["namespace"] == namespace]
        if "search.in(id_documento, '" in filtro:
            permitido = set(filtro.split("search.in(id_documento, '")[1].split("'")[0].split("|"))
            lista = [item for item in lista if item["id_documento"] in permitido]
        if "source_id eq '" in filtro:
            fuente = filtro.split("source_id eq '")[1].split("'")[0]
            lista = [item for item in lista if item["source_id"] == fuente]
        if "source_kind eq '" in filtro:
            tipo = filtro.split("source_kind eq '")[1].split("'")[0]
            lista = [item for item in lista if item["source_kind"] == tipo]
        if cuerpo.get("facets"):
            conteo: dict[str, int] = {}
            for item in self.documento.values():
                conteo[item["namespace"]] = conteo.get(item["namespace"], 0) + 1
            return {"value": [], "@search.facets": {"namespace": [{"value": clave, "count": valor} for clave, valor in conteo.items()]}}
        lista.sort(key=lambda item: item["id"])
        inicio = cuerpo.get("skip", 0)
        lista = lista[inicio:inicio + cuerpo.get("top", 50)]
        if cuerpo.get("vectorQueries") and "search" not in cuerpo:
            return {"value": [{**item, "@search.score": self.puntaje_vector.get(item["id_documento"], 0.9)}
                              for item in lista]}
        return {"value": [{**item, "@search.score": 0.03} for item in lista]}


def _servicio(falso: AzureFalso) -> ConocimientoAzureService:
    return ConocimientoAzureService(_configuracion(), cliente=httpx.Client(transport=httpx.MockTransport(falso)))


def _documento(namespace: str, source_id: str, texto: str, kind: str = "simulated_fixture") -> Document:
    return Document(page_content=texto, id=f"{namespace}:{source_id}", metadata={
        "namespace": namespace, "source_id": source_id, "source_kind": kind, "chunk": 0,
        "source_ref": f"agentes/analista/fuentes/glosario.json#{source_id}",
    })


def test_configuracion_incompleta_no_construye_el_cliente():
    with pytest.raises(ConocimientoAzureError) as error:
        ConocimientoAzureService(ConfiguracionAzure())
    assert error.value.code == "AZURE_CREDENCIALES_FALTANTES"


def test_la_configuracion_no_muestra_las_claves():
    texto = repr(_configuracion())
    assert "clave-busqueda" not in texto and "clave-openai" not in texto


def test_crea_el_indice_solo_si_falta_con_vector_y_namespace():
    falso = AzureFalso(indice_existe=False)
    _servicio(falso).create_index_if_missing()
    campo = {item["name"]: item for item in falso.indice["fields"]}
    assert campo["vector"]["dimensions"] == DIMENSION and campo["vector"]["stored"] is False
    assert campo["namespace"]["filterable"] and campo["namespace"]["facetable"]
    assert campo["contenido"]["searchable"] and campo["id"]["key"]
    assert [metodo for metodo, _ruta, _cuerpo in falso.solicitud].count("PUT") == 1
    _servicio(falso).create_index_if_missing()
    assert [metodo for metodo, _ruta, _cuerpo in falso.solicitud].count("PUT") == 1


def test_indice_con_otra_dimension_es_incompatible_y_no_se_toca():
    falso = AzureFalso(dimension=1536)
    with pytest.raises(ConocimientoAzureError) as error:
        _servicio(falso).create_index_if_missing()
    assert error.value.code == "AZURE_SEARCH_INDICE_INCOMPATIBLE"
    assert all(metodo == "GET" for metodo, _ruta, _cuerpo in falso.solicitud)


def test_guarda_busca_hibrido_y_filtra_por_namespace():
    falso = AzureFalso()
    servicio = _servicio(falso)
    servicio.create_vector_store(namespace="glosario").add_documents(
        [_documento("glosario", "G-1", "Póliza: contrato de seguro")], ids=["glosario:G-1"])
    servicio.create_vector_store(namespace="estandares").add_documents(
        [_documento("estandares", "E-1", "Usar nombres en singular")], ids=["estandares:E-1"])
    resultado = servicio.create_vector_store(namespace="glosario").similarity_search_with_score("póliza", k=3)
    assert [documento.metadata["source_id"] for documento, _score in resultado] == ["G-1"]
    documento, score = resultado[0]
    # El puntaje es la similitud coseno de la consulta vectorial (0,9 en Azure = 0,889 de coseno).
    assert documento.page_content == "Póliza: contrato de seguro" and score == pytest.approx(1 - 0.1 / 0.9)
    busqueda = [cuerpo for _metodo, ruta, cuerpo in falso.solicitud
                if ruta.endswith("/docs/search") and "search" in (cuerpo or {})][-1]
    assert busqueda["search"] == "póliza" and busqueda["vectorQueries"][0]["k"] == 3
    assert busqueda["filter"] == "namespace eq 'glosario'"


def test_descarta_los_resultados_que_no_llegan_a_la_similitud_minima(monkeypatch):
    """Un requerimiento sin relación no recibe resultados solo por ser los «más parecidos»."""
    monkeypatch.delenv("CONOCIMIENTO_SIMILITUD_MINIMA", raising=False)
    falso = AzureFalso()
    servicio = _servicio(falso)
    servicio.create_vector_store(namespace="glosario").add_documents([
        _documento("glosario", "G-1", "Matrícula: inscripción de cursos"),
        _documento("glosario", "G-2", "Retiro: baja de un curso matriculado"),
    ], ids=["glosario:G-1", "glosario:G-2"])
    id_relevante = next(item["id_documento"] for item in falso.documento.values() if item["source_id"] == "G-2")
    id_lejano = next(item["id_documento"] for item in falso.documento.values() if item["source_id"] == "G-1")
    falso.puntaje_vector = {id_relevante: 0.8, id_lejano: 0.55}  # coseno 0,75 y 0,18
    resultado = servicio.create_vector_store(namespace="glosario").similarity_search_with_score("retiro", k=5)
    assert [documento.metadata["source_id"] for documento, _score in resultado] == ["G-2"]
    assert resultado[0][1] == pytest.approx(0.75)


def test_sin_resultado_relevante_devuelve_lista_vacia_y_con_cero_no_filtra(monkeypatch):
    falso = AzureFalso()
    servicio = _servicio(falso)
    servicio.create_vector_store(namespace="glosario").add_documents(
        [_documento("glosario", "G-1", "Matrícula: inscripción de cursos")], ids=["glosario:G-1"])
    falso.puntaje_vector = {item["id_documento"]: 0.52 for item in falso.documento.values()}  # coseno 0,08
    almacen = servicio.create_vector_store(namespace="glosario")
    assert almacen.similarity_search_with_score("pantalla de cocina", k=5) == []
    monkeypatch.setenv("CONOCIMIENTO_SIMILITUD_MINIMA", "0")
    assert len(almacen.similarity_search_with_score("pantalla de cocina", k=5)) == 1


def test_la_clave_del_documento_es_valida_para_azure():
    clave = clave_documento("glosario:abc123")
    assert ":" not in clave and clave.replace("-", "").replace("_", "").isalnum()


def test_filtro_odata_escapa_comillas_y_rechaza_campos_no_permitidos():
    filtro = filtro_odata("hu_aprobadas", {"source_kind": {"$eq": "approved_history"}, "source_id": "O'Brien"})
    assert filtro == "namespace eq 'hu_aprobadas' and source_kind eq 'approved_history' and source_id eq 'O''Brien'"
    with pytest.raises(ConocimientoAzureError):
        filtro_odata("glosario", {"contenido": {"$eq": "x"}})
    with pytest.raises(ValueError):
        filtro_odata("otro", {})


def test_indice_lista_trae_borra_y_cuenta():
    falso = AzureFalso()
    servicio = _servicio(falso)
    servicio.create_vector_store(namespace="glosario").add_documents(
        [_documento("glosario", "G-1", "uno"), _documento("glosario", "G-2", "dos")], ids=["glosario:G-1", "glosario:G-2"])
    indice = servicio.get_vector_index()
    assert indice.list(namespace="glosario") == ["glosario:G-1", "glosario:G-2"]
    traido = indice.fetch(ids=["glosario:G-2"], namespace="glosario")
    assert traido["vectors"]["glosario:G-2"]["metadata"]["source_id"] == "G-2"
    consulta = indice.query(vector=[1.0], namespace="glosario", top_k=10, filter={"source_id": {"$eq": "G-1"}})
    assert [item["id"] for item in consulta["matches"]] == ["glosario:G-1"]
    assert indice.describe_index_stats()["namespaces"]["glosario"]["vector_count"] == 2
    indice.delete(ids=["glosario:G-1"], namespace="glosario")
    assert indice.list(namespace="glosario") == ["glosario:G-2"]


@pytest.mark.parametrize(("estado", "codigo"), [
    (401, "AZURE_SEARCH_AUTENTICACION_FALLIDA"),
    (429, "AZURE_SEARCH_LIMITE_SOLICITUDES"),
    (500, "AZURE_SEARCH_NO_DISPONIBLE"),
])
def test_errores_saneados_sin_detalle_del_servicio(estado, codigo, monkeypatch):
    monkeypatch.setattr("agentes.conocimiento.azure_service.time.sleep", lambda _segundo: None)
    transporte = httpx.MockTransport(lambda _request: httpx.Response(estado, json={"error": {"message": "secreto interno"}}))
    servicio = ConocimientoAzureService(_configuracion(), cliente=httpx.Client(transport=transporte))
    with pytest.raises(ConocimientoAzureError) as error:
        servicio.validate_index()
    assert error.value.code == codigo and "secreto" not in str(error.value)


def test_el_recuperador_marca_los_resultados_como_azure():
    from agentes.analista.core.agent_registry import AgentId
    from agentes.conocimiento.batches import prepare_batches
    from agentes.conocimiento.sources import AuthorizedSourceLoader

    servicio = _servicio(AzureFalso())
    lote = prepare_batches(AuthorizedSourceLoader().load_json_source("estandares")[:1])[0]
    servicio.create_vector_store(namespace="estandares").add_documents(
        list(lote.documents), ids=[documento.id for documento in lote.documents])
    recuperador = KnowledgeRetriever(client_factory=lambda: servicio, local_source_provider=lambda: [])
    resultado = recuperador.search(agent_role=AgentId.ANALYST, query=lote.documents[0].page_content[:80], namespace="estandares")
    assert resultado.status == "ok" and resultado.backend == "azure"
    assert [fuente.source_id for fuente in resultado.sources] == [lote.source_id]
    assert resultado.sources[0].backend == "azure"


def test_la_ingesta_real_carga_los_estandares_en_azure():
    falso = AzureFalso(indice_existe=False)
    resultado = run_ingestion(fuente="estandares", crear_indice=True, client_factory=lambda: _servicio(falso))
    assert resultado["status"] == "success", resultado["errors"]
    assert resultado["namespaces"]["estandares"]["upserted"] > 0
    assert {item["namespace"] for item in falso.documento.values()} == {"estandares"}


def test_azure_sin_claves_no_esta_configurado(monkeypatch):
    for variable in ("AZURE_SEARCH_ENDPOINT", "AZURE_SEARCH_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY"):
        monkeypatch.delenv(variable, raising=False)
    assert proveedor.conocimiento_configurado() is False
    assert proveedor.crear_vectorizador() is None


def test_la_huella_lleva_el_almacen_y_no_recarga_sin_cambios(monkeypatch, tmp_path):
    class Repositorio:
        def __init__(self) -> None:
            self.huella: dict[str, str] = {}

        def obtener_huella(self, fuente):
            return self.huella.get(fuente)

        def guardar_huella(self, fuente, huella):
            self.huella[fuente] = huella

        def huella_repositorio(self):
            return "repo-1"

    repositorio = Repositorio()
    cargada: list[str] = []
    sincronizador = SincronizadorConocimiento(
        repositorio=repositorio, ingestar=lambda fuente: cargada.append(fuente) or {"status": "success"},
        contar_namespace=lambda: {"glosario": 5}, preparar_codigo=lambda: None, habilitado=lambda: True,
    )
    assert sincronizador.sincronizar(["repositorio"]) == {"repositorio": "cargada"}
    assert repositorio.huella["repositorio"] == hashlib.sha256(b"azure:repo-1").hexdigest()
    assert len(repositorio.huella["repositorio"]) == 64  # cabe en la columna huella (String(64))
    assert sincronizador.sincronizar(["repositorio"]) == {"repositorio": "sin_cambios"}


def test_si_azure_limita_espera_y_reintenta(monkeypatch):
    espera: list[float] = []
    monkeypatch.setattr("agentes.conocimiento.azure_service.time.sleep", espera.append)
    falso = AzureFalso()
    contador = {"n": 0}

    def con_limite(request):
        if request.url.path.endswith("/embeddings") and contador["n"] < 2:
            contador["n"] += 1
            return httpx.Response(429, headers={"retry-after-ms": "1500"}, json={})
        return falso(request)

    servicio = ConocimientoAzureService(_configuracion(), cliente=httpx.Client(transport=httpx.MockTransport(con_limite)))
    servicio.create_vector_store(namespace="glosario").add_documents(
        [_documento("glosario", "G-1", "uno")], ids=["glosario:G-1"])
    assert espera == [1.5, 1.5] and len(falso.documento) == 1
