"""HU del mismo sistema para el aviso de HU duplicada y las HU similares (corre también contra SQL Server en CI)."""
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


SISTEMA = "11111111-1111-1111-1111-111111111111"
OTRO_SISTEMA = "22222222-2222-2222-2222-222222222222"


def test_lista_solo_las_hu_aprobadas_del_mismo_sistema(tmp_path):
    repo = RepositorioHU(tmp_path / "repo.db")
    repo.guardar_hu({**HU, "sistema_id": SISTEMA})
    repo.guardar_hu({**HU, "id": "0b3f6f0e-52c8-4f0b-9c1e-6a1d2f3b4c02", "codigo": "HU-OTRO-001", "sistema_id": OTRO_SISTEMA})
    lista = repo.listar_hu_para_comparar(10, SISTEMA)
    assert [item["codigo"] for item in lista] == ["HU-POL-001"]
    assert lista[0]["requerimiento"].startswith("Negocio pide")
    assert json.loads(lista[0]["historia"])["iWant"] == "ajustar la vigencia"
    assert repo.listar_hu_para_comparar(10, None) == []  # sin sistema no hay con qué comparar
    assert repo.sistema_de_hu(HU["id"]) == SISTEMA


def test_lista_las_hu_en_proceso_del_mismo_sistema(tmp_path):
    repo = RepositorioHU(tmp_path / "repo.db")
    base = {"hilo": "h", "modo": "pre_grooming", "etapa": "analista", "punto_control": None}
    repo.guardar_workflow({**base, "id": "0b3f6f0e-52c8-4f0b-9c1e-6a1d2f3b4c03", "titulo": "Teléfono opcional",
                           "estado": "esperando", "sistema_id": SISTEMA,
                           "formulario": {"description": "El teléfono deja de ser obligatorio", "codigoHu": "HU-MAT-EST-002"}})
    repo.guardar_workflow({**base, "id": "0b3f6f0e-52c8-4f0b-9c1e-6a1d2f3b4c04", "titulo": "Terminada",
                           "estado": "completado", "sistema_id": SISTEMA, "formulario": {}})
    repo.guardar_workflow({**base, "id": "0b3f6f0e-52c8-4f0b-9c1e-6a1d2f3b4c05", "titulo": "De otro sistema",
                           "estado": "esperando", "sistema_id": OTRO_SISTEMA, "formulario": {}})
    lista = repo.listar_en_proceso_para_comparar(SISTEMA)
    assert [(item["titulo"], item["codigo"]) for item in lista] == [("Teléfono opcional", "HU-MAT-EST-002")]
    assert lista[0]["requerimiento"] == "El teléfono deja de ser obligatorio"


def test_las_hu_aprobadas_antes_toman_su_sistema_del_formulario(tmp_path):
    repo = RepositorioHU(tmp_path / "repo.db")
    repo.guardar_hu(HU)
    repo.guardar_historia(HU["id"], {"id": HU["id"], "system": "Matrícula Demo"})
    assert repo.hu_sin_sistema() == [{"id": HU["id"], "sistema": "Matrícula Demo"}]
    repo.asignar_sistema_hu(HU["id"], SISTEMA)
    assert repo.hu_sin_sistema() == []
