"""Lista de HU aprobadas para el aviso de HU duplicada (corre también contra SQL Server en CI)."""
from __future__ import annotations

import json

from agentes.analista.memory.repositorio import RepositorioHU

HU = {
    "id": "0b3f6f0e-52c8-4f0b-9c1e-6a1d2f3b4c01",
    "codigo": "HU-POL-001",
    "titulo": "Modificar vigencia de cobertura adicional",
    "tipo_informacion": "Minuta",
    "requerimiento": "Negocio pide ajustar la vigencia de la cobertura adicional en renovaciones.",
    "historia": {"asA": "analista de pólizas", "iWant": "ajustar la vigencia", "soThat": "la renovación sea consistente"},
    "criterios": [{"text": "La vigencia se valida al guardar", "given": "", "when": "", "then": ""}],
    "aclaraciones": [],
}


def test_lista_las_hu_aprobadas_para_compararlas_con_un_requerimiento(tmp_path):
    repo = RepositorioHU(tmp_path / "repo.db")
    repo.guardar_hu(HU)
    lista = repo.listar_hu_para_comparar(10)
    assert [item["codigo"] for item in lista] == ["HU-POL-001"]
    assert lista[0]["requerimiento"].startswith("Negocio pide")
    assert json.loads(lista[0]["historia"])["iWant"] == "ajustar la vigencia"
