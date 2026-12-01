"""Coherencia entre las fuentes del conocimiento y el código del sistema que revisa el Asesor.

Las fuentes (glosario, estándares, HU históricas) describen el mismo sistema que el código de
``ejemplos/matricula_demo``. Si el código cambia y una fuente queda desactualizada, esta prueba
falla y dice qué entrada revisar.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from agentes.analista.mcp.repositories import load_sources

RAIZ_CODIGO = Path(__file__).resolve().parents[4] / "ejemplos" / "matricula_demo"
ARCHIVO_REGLA = RAIZ_CODIGO / "web" / "src" / "models" / "regla.ts"
_RUTA = re.compile(r"(?:web/src/[\w/.-]+\.tsx?|mapa_dependencias\.md|README\.md)")
_CONSTANTE = re.compile(r"export const (\w+) = (\d+)\b")
_VALOR_CITADO = re.compile(r"\b([A-Z][A-Z_]{3,}) = (\d+)\b")


def _texto(ruta: str) -> str:
    archivo = RAIZ_CODIGO / ruta
    assert archivo.is_file(), f"No existe {ruta} en ejemplos/matricula_demo"
    return archivo.read_text(encoding="utf-8")


def _constante_regla() -> dict[str, str]:
    return dict(_CONSTANTE.findall(ARCHIVO_REGLA.read_text(encoding="utf-8")))


def _estandar(prefijo: tuple[str, ...]) -> list[dict]:
    return [entrada for entrada in load_sources()["estandares"] if entrada["id"].startswith(prefijo)]


def test_las_reglas_vigentes_citan_un_archivo_y_un_simbolo_que_existen():
    lista_regla = _estandar(("RN-",))
    assert len(lista_regla) >= 15
    for regla in lista_regla:
        assert regla["regla"].startswith("[REGLA vigente del sistema]"), regla["id"]
        ruta, _, simbolo = regla["referencia"].partition(" · ")
        contenido = _texto(ruta)
        assert simbolo and simbolo in contenido, f"{regla['id']}: «{simbolo}» no aparece en {ruta}"


def test_los_valores_citados_en_las_reglas_coinciden_con_regla_ts():
    constante = _constante_regla()
    assert {"MAXIMO_CREDITO_PERIODO", "EDAD_MINIMA", "DIGITO_TELEFONO", "NOTA_APROBACION"} <= constante.keys()
    texto_fuente = [(e["id"], e["regla"]) for e in load_sources()["estandares"]]
    texto_fuente += [(g["termino"], g["definicion"] + " " + g["fuente"]) for g in load_sources()["glosario"]]
    for identificador, texto in texto_fuente:
        for nombre, valor in _VALOR_CITADO.findall(texto):
            if nombre in constante:
                assert constante[nombre] == valor, f"{identificador}: {nombre} = {valor}, pero en regla.ts vale {constante[nombre]}"


@pytest.mark.parametrize(("nombre", "valor_texto"), [
    ("MAXIMO_CREDITO_PERIODO", "18 créditos"),
    ("EDAD_MINIMA", "16 años"),
    ("NOTA_APROBACION", "70"),
    ("NOTA_AMPLIACION", "60"),
    ("CREDITO_PLAN", "120"),
])
def test_las_cifras_en_palabras_coinciden_con_regla_ts(nombre, valor_texto):
    valor = _constante_regla()[nombre]
    assert valor_texto.split()[0] == valor, f"Las fuentes dicen {valor_texto} pero {nombre} = {valor}: actualiza las fuentes"


def test_el_glosario_y_el_mapa_de_modulos_apuntan_a_archivos_que_existen():
    for entrada in load_sources()["glosario"]:
        lista_ruta = _RUTA.findall(entrada["fuente"])
        assert lista_ruta, f"«{entrada['termino']}» no dice en qué archivo vive"
        for ruta in lista_ruta:
            _texto(ruta)
    for modulo in _estandar(("MODU-",)):
        _texto(modulo["referencia"])


def test_las_hu_historicas_nombran_servicios_que_existen():
    nombre_servicio = {archivo.stem for archivo in (RAIZ_CODIGO / "web" / "src" / "services").glob("*.ts")}
    for hu in load_sources()["historias"]:
        citado = set(re.findall(r"\b(\w+Service)\b", str(hu.get("resumen", ""))))
        assert citado <= nombre_servicio, f"{hu['id']} cita {sorted(citado - nombre_servicio)}"


def test_las_reglas_simuladas_no_existen_en_el_codigo():
    # Una regla marcada como simulada no debe estar implementada: si se implementa, pasa a RN-.
    codigo = " ".join(archivo.read_text(encoding="utf-8").casefold() for archivo in RAIZ_CODIGO.rglob("*.ts*"))
    for palabra in ("retirar", "listaespera", "ampliacionextraordinaria"):
        assert palabra not in codigo.replace(" ", "")
