"""Fuentes de un sistema generadas a partir de su código (solo lectura, sin ejecutar nada).

Basta con el enlace del repositorio: se lee el texto de los archivos y se generan tres tipos de fuente
(la evidencia ``ruta · símbolo`` se guarda para comparar en la próxima lectura, pero no se muestra):

- **Reglas:** constantes con nombre en mayúsculas (TypeScript/JavaScript ``export const``, C# ``const`` o
  ``static readonly``, Python a nivel de módulo). El valor queda guardado para avisar cuando cambie.
- **Glosario:** tipos del dominio (``interface``, ``type``, ``class``, ``record``, ``enum``) con sus campos.
- **Mapa de módulos:** las filas de ``mapa_dependencias.md`` si existe; si no, las pantallas y servicios.

Los textos se escriben para la persona usuaria (palabras separadas, sin comillas ni tipos del lenguaje). Quedan
vigentes de una vez: la persona los edita, los elimina o agrega lo que falte.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from agentes.conocimiento.repositorio_codigo import CARPETA_EXCLUIDA, MAXIMO_BYTE_ARCHIVO, es_archivo_codigo

TIPO_GLOSARIO = "glosario"
TIPO_REGLA = "regla"
TIPO_MODULO = "modulo"
LISTA_TIPO = (TIPO_GLOSARIO, TIPO_REGLA, TIPO_MODULO)
MAXIMO_PROPUESTA_TIPO = 200

_CONSTANTE_TS = re.compile(r"^\s*export\s+const\s+([A-Z][A-Z0-9_]{2,})\s*(?::[^=]+)?=\s*(.+?)\s*;?\s*$")
_CONSTANTE_CS = re.compile(
    r"^\s*(?:public|internal)\s+(?:static\s+readonly|const)\s+[\w<>\[\],?]+\s+([A-Z][A-Za-z0-9_]{2,})\s*=\s*(.+?)\s*;\s*$")
_CONSTANTE_PY = re.compile(r"^([A-Z][A-Z0-9_]{2,})\s*(?::\s*[^=]+)?=\s*(.+?)\s*$")
_TIPO_TS = re.compile(r"^\s*export\s+(?:interface|type|class|enum)\s+([A-Z]\w*)")
_TIPO_CS = re.compile(r"^\s*(?:public|internal)\s+(?:sealed\s+|abstract\s+|partial\s+)*(?:class|record|enum|interface)\s+([A-Z]\w*)")
_TIPO_PY = re.compile(r"^class\s+([A-Z]\w*)")
_CAMPO_TS = re.compile(r"^\s*(?:readonly\s+)?([a-zA-Z_]\w*)\??\s*:")
_CAMPO_CS = re.compile(r"^\s*public\s+[\w<>\[\],?]+\s+([A-Z]\w*)\s*\{\s*get")
_CAMPO_PY = re.compile(r"^\s+([a-z_]\w*)\s*:\s*[\w\[\], |.]+")
_FILA_MAPA = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|")
# Nombres que son de la interfaz o de la infraestructura, no del negocio.
_SUFIJO_TECNICO = ("Props", "Component", "Service", "Error", "Exception", "Controller", "Page", "Context", "State")
# Carpetas de interfaz o utilitarias: sus tipos no son términos del negocio.
_TIPO_PRIMITIVO = frozenset({"string", "number", "boolean", "Date", "null", "undefined", "any", "unknown"})
_CARPETA_TECNICA = frozenset({"components", "ui", "lib", "utils", "hooks", "layout"})


@dataclass(frozen=True, slots=True)
class Propuesta:
    tipo: str
    clave: str
    titulo: str
    texto: str
    evidencia: str
    simbolo: str | None = None
    valor: str | None = None
    confianza: int = 70


def humanizar(nombre: str) -> str:
    """MAXIMO_CREDITO_PERIODO → «Maximo credito periodo»; RegistroHistorial → «Registro historial»."""
    if "_" in nombre or nombre.isupper():
        palabra = [parte.lower() for parte in nombre.split("_") if parte]
    else:
        palabra = [parte.lower() for parte in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z0-9]+", nombre)]
    texto = " ".join(palabra)
    return texto[:1].upper() + texto[1:]


def _palabra(nombre: str) -> str:
    """fechaNacimiento → «fecha nacimiento»: un campo como palabras, en minúscula."""
    return humanizar(nombre).lower()


def _valor_legible(valor: str) -> str:
    """'I Cuatrimestre 2027' → I Cuatrimestre 2027: sin comillas de texto ni marcas del lenguaje."""
    texto = valor.strip().removesuffix(" as const").strip()
    if len(texto) >= 2 and texto[0] == texto[-1] and texto[0] in "'\"`":
        texto = texto[1:-1]
    return texto


def _comentario_previo(lista_linea: list[str], indice: int) -> str:
    """El comentario de documentación justo encima de una línea (/** */, //, /// o #), sin marcas."""
    parte: list[str] = []
    i = indice - 1
    while i >= 0:
        linea = lista_linea[i].strip()
        if linea.startswith(("//", "#")) or linea.startswith(("*", "/**", "*/")):
            limpio = re.sub(r"^(///?|#|/\*\*|\*/|\*)\s?", "", linea).replace("*/", "").strip()
            if limpio and not limpio.startswith("<"):
                parte.insert(0, limpio)
            i -= 1
            continue
        break
    return " ".join(parte).strip()


def _docstring_inicial(texto: str) -> str:
    coincidencia = re.match(r'\s*(?:"""(.+?)"""|/\*\*(.+?)\*/)', texto, re.DOTALL)
    if not coincidencia:
        return ""
    cuerpo = coincidencia.group(1) or coincidencia.group(2) or ""
    return " ".join(linea.strip(" *") for linea in cuerpo.splitlines() if linea.strip(" *")).strip()


def _lista_archivo(raiz: Path) -> list[Path]:
    lista: list[Path] = []
    for ruta in sorted(raiz.rglob("*")):
        relativa = ruta.relative_to(raiz)
        if any(parte.startswith(".") or parte in CARPETA_EXCLUIDA for parte in relativa.parts[:-1]):
            continue
        if ruta.is_symlink() or not ruta.is_file() or not es_archivo_codigo(ruta.name):
            continue
        if ruta.stat().st_size > MAXIMO_BYTE_ARCHIVO:
            continue
        lista.append(ruta)
    return lista


def _leer(ruta: Path) -> str | None:
    try:
        return ruta.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None


def _campo(lista_linea: list[str], inicio: int, sufijo: str) -> list[str]:
    patron = {".cs": _CAMPO_CS, ".py": _CAMPO_PY}.get(sufijo, _CAMPO_TS)
    lista_campo: list[str] = []
    profundidad = 0
    for linea in lista_linea[inicio:inicio + 60]:
        profundidad += linea.count("{") - linea.count("}")
        coincidencia = patron.match(linea)
        if coincidencia and coincidencia.group(1) not in lista_campo:
            lista_campo.append(coincidencia.group(1))
        if sufijo != ".py" and profundidad <= 0 and "}" in linea:
            break
        if sufijo == ".py" and linea.strip() and not linea.startswith((" ", "\t")) and linea is not lista_linea[inicio]:
            break
    return lista_campo[:20]


def _regla_y_glosario(raiz: Path, ruta: Path, texto: str) -> tuple[list[Propuesta], list[Propuesta]]:
    relativa = ruta.relative_to(raiz).as_posix()
    sufijo = ruta.suffix
    lista_linea = texto.splitlines()
    regla: list[Propuesta] = []
    glosario: list[Propuesta] = []
    patron_constante = {".cs": _CONSTANTE_CS, ".py": _CONSTANTE_PY}.get(sufijo, _CONSTANTE_TS)
    patron_tipo = {".cs": _TIPO_CS, ".py": _TIPO_PY}.get(sufijo, _TIPO_TS)
    for indice, linea in enumerate(lista_linea):
        if sufijo != ".md":
            constante = patron_constante.match(linea)
            if constante:
                nombre, valor = constante.group(1), constante.group(2).removesuffix(" as const").strip()[:300]
                comentario = _comentario_previo(lista_linea, indice)
                cuerpo = f"{comentario} " if comentario else ""
                regla.append(Propuesta(
                    TIPO_REGLA, nombre, humanizar(nombre), f"{cuerpo}Valor actual: {_valor_legible(valor)}.".strip(),
                    f"{relativa} · {nombre}", simbolo=nombre, valor=valor, confianza=90 if comentario else 70,
                ))
                continue
            tipo = patron_tipo.match(linea)
            tecnica = bool({parte.casefold() for parte in Path(relativa).parts[:-1]} & _CARPETA_TECNICA)
            if tipo and not tecnica and not tipo.group(1).endswith(_SUFIJO_TECNICO):
                nombre = tipo.group(1)
                comentario = _comentario_previo(lista_linea, indice)
                if "{" not in linea and "=" in linea:
                    alias = linea.split("=", 1)[1]
                    if "<" in alias or "(" in alias:
                        continue  # Pick<…>, funciones: derivados de otro tipo, no un término nuevo
                    # type X = 'a' | 'b': un conjunto de valores, no una estructura con campos.
                    lista_campo = [valor.strip(" '\"`;") for valor in alias.split("|")
                                   if valor.strip(" '\"`;") and valor.strip(" ;") not in _TIPO_PRIMITIVO]
                    detalle = f"Puede ser: {', '.join(lista_campo)}." if lista_campo else ""
                else:
                    lista_campo = _campo(lista_linea, indice, sufijo)
                    detalle = f"Incluye: {', '.join(_palabra(campo) for campo in lista_campo)}." if lista_campo else ""
                glosario.append(Propuesta(
                    TIPO_GLOSARIO, nombre.casefold(), humanizar(nombre),
                    " ".join(parte for parte in (comentario, detalle) if parte) or "El código no lo describe: complete la descripción.",
                    f"{relativa} · {nombre}", simbolo=nombre, valor=", ".join(lista_campo) or None,
                    confianza=85 if comentario else 65,
                ))
    return regla, glosario


def _modulo_desde_mapa(texto: str, raiz: Path) -> list[Propuesta]:
    lista: list[Propuesta] = []
    for linea in texto.splitlines():
        fila = _FILA_MAPA.match(linea)
        if not fila:
            continue
        ruta, responsabilidad = fila.group(1).strip(), fila.group(2).strip()
        candidata = next((r for r in (raiz / ruta, raiz / "web" / "src" / ruta) if r.is_file()), None)
        evidencia = candidata.relative_to(raiz).as_posix() if candidata else ruta
        nombre = Path(ruta).stem.split(".")[0]
        lista.append(Propuesta(TIPO_MODULO, evidencia, humanizar(nombre), responsabilidad[:500], evidencia, confianza=90))
    return lista


def _modulo_desde_carpeta(raiz: Path, lista_archivo: list[Path]) -> list[Propuesta]:
    lista: list[Propuesta] = []
    for ruta in lista_archivo:
        partes = {parte.casefold() for parte in ruta.relative_to(raiz).parts[:-1]}
        if not partes & {"pages", "paginas", "pantallas", "services", "servicios", "controllers"}:
            continue
        texto = _leer(ruta) or ""
        relativa = ruta.relative_to(raiz).as_posix()
        descripcion = _docstring_inicial(texto) or f"Archivo {ruta.name}."
        nombre = re.sub(r"(Page|Service|Component|Controller)$", "", ruta.stem.split(".")[0])
        lista.append(Propuesta(TIPO_MODULO, relativa, humanizar(nombre), descripcion[:500], relativa,
                               confianza=75 if _docstring_inicial(texto) else 55))
    return lista


def proponer_fuente(raiz: Path) -> list[Propuesta]:
    """Todas las propuestas del código bajo ``raiz``; las claves no se repiten dentro de un tipo."""
    lista_archivo = _lista_archivo(raiz)
    por_tipo: dict[str, dict[str, Propuesta]] = {tipo: {} for tipo in LISTA_TIPO}
    for ruta in lista_archivo:
        texto = _leer(ruta)
        if texto is None:
            continue
        regla, glosario = _regla_y_glosario(raiz, ruta, texto)
        for propuesta in [*regla, *glosario]:
            por_tipo[propuesta.tipo].setdefault(propuesta.clave, propuesta)
    mapa = raiz / "mapa_dependencias.md"
    texto_mapa = _leer(mapa) if mapa.is_file() else None
    modulo = _modulo_desde_mapa(texto_mapa, raiz) if texto_mapa else []
    for propuesta in modulo or _modulo_desde_carpeta(raiz, lista_archivo):
        por_tipo[TIPO_MODULO].setdefault(propuesta.clave, propuesta)
    return [propuesta for tipo in LISTA_TIPO for propuesta in list(por_tipo[tipo].values())[:MAXIMO_PROPUESTA_TIPO]]
