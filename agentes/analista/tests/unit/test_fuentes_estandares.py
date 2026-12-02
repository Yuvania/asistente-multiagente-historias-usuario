"""Las fuentes comunes de la organización (estándares y checklist): valen para todos los sistemas.

El glosario y las reglas de cada sistema salen de la base (ver test_conocimiento_sistema.py)."""
import re
import uuid

from agentes.analista.mcp import tools
from agentes.analista.mcp.repositories import load_sources

# Nombres propios que no deben aparecer en las fuentes; se arman por partes para no escribirlos en el código.
PALABRAS_PROHIBIDAS = tuple("".join(partes) for partes in (("ka", "dsi"), ("po", "pular seg"), ("fc", "sc"), ("it", "op")))

REQUERIMIENTO_CAMPO = (
    "Agregar un campo monto de cobro de matrícula en moneda dólares al formulario de estudiante "
    "y mostrarlo en la tabla de resultados"
)


def test_standards_load_with_unique_ids_and_valid_contract_fields():
    entries = load_sources()["estandares"]
    ids = [entry["id"] for entry in entries]
    assert len(ids) == len(set(ids))
    for entry in entries:
        model = tools.StandardEntry.model_validate({key: entry[key] for key in tools.StandardEntry.model_fields})
        assert model.regla and model.referencia
    for expected in ("FORM-01", "FORM-08", "TABL-02", "BOTO-02", "BOTO-07", "MENS-01", "MENS-05", "ADJU-01", "ADJU-06", "IDEN-02", "A11Y-01", "CODI-03"):
        assert expected in ids
    # Nada de un sistema en particular: reglas, módulos y simulaciones de un sistema viven en la base.
    assert not [identificador for identificador in ids if identificador.startswith(("RN-", "SIM-", "MODU-"))]


def test_field_change_query_returns_form_and_numeric_standards():
    result = tools.consultar_estandares(REQUERIMIENTO_CAMPO, 5)
    ids = {item.id for item in result.estandares}
    assert result.total == len(result.estandares) <= 5
    assert ids & {"FORM-05", "FORM-08", "FORM-01"}


def _descripciones(result):
    return [item.descripcion for category in result.categorias for item in category.items]


def test_checklist_ids_are_unique_guids():
    entries = load_sources()["checklist"]
    ids = [entry["id"] for entry in entries]
    assert len(ids) == len(set(ids))
    for value in ids:
        assert str(uuid.UUID(value)) == value


def test_checklist_asks_about_field_definition_when_a_form_field_changes():
    result = tools.aplicar_checklist_vacios(REQUERIMIENTO_CAMPO, 5)
    assert "nombre exacto, tipo de dato" in " ".join(_descripciones(result))


def test_checklist_is_general_and_covers_required_fields_and_permissions():
    texto = " ".join(entry["descripcion"] for entry in load_sources()["checklist"])
    assert "Qué campos son obligatorios" in texto
    assert "Qué roles pueden ver y ejecutar" in texto
    assert len(load_sources()["checklist"]) <= 25


def test_checklist_asks_about_impact_on_other_screens_and_grades():
    texto = " ".join(entry["descripcion"] for entry in load_sources()["checklist"]).casefold()
    assert "otras pantallas" in texto
    assert "nota final" in texto
    for fuera_de_dominio in ("póliza", "cobertura", "asegurad", "endoso"):
        assert fuera_de_dominio not in texto


def test_sources_do_not_name_real_systems_or_companies():
    for fuente in load_sources().values():
        texto = " ".join(str(entry) for entry in fuente).lower()
        for prohibido in PALABRAS_PROHIBIDAS:
            assert prohibido not in texto
