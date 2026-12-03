"""Barandas de la estructura del proyecto (ver docs/arquitectura.md).

Si una persona o una herramienta de IA agrega un agente y olvida una pieza, estas pruebas fallan con un mensaje
que dice qué falta. No se relajan para que pasen: se completa lo que falta.
"""
import ast
import re
from pathlib import Path

import pytest

from agentes.analista.core.agent_registry import _TOOL_NAMESPACE, AgentId
from agentes.equipo import listar_definicion

RAIZ = Path(__file__).resolve().parents[4]
EQUIPO = RAIZ / "agentes" / "equipo"
DEFINICION = listar_definicion()
PLANTILLA_SERVIDOR = (EQUIPO / "analista" / "servidor_mcp.py").read_text(encoding="utf-8")


def test_cada_carpeta_del_equipo_es_un_agente_registrado():
    carpeta = {ruta.name for ruta in EQUIPO.iterdir() if ruta.is_dir() and not ruta.name.startswith(("_", "."))}
    assert carpeta == {definicion.id for definicion in DEFINICION}
    assert {agente.value for agente in AgentId} == carpeta


@pytest.mark.parametrize("definicion", DEFINICION, ids=lambda definicion: definicion.id)
def test_cada_agente_tiene_prompt_versionado_y_servidor_mcp_estandar(definicion):
    prompt = definicion.ruta_prompt.read_text(encoding="utf-8")
    assert re.search(r"^\*\*Versión editorial:\*\*\s*\d+\.\d+\.\d+", prompt, re.MULTILINE), \
        f"{definicion.id}/prompt.md debe declarar «**Versión editorial:** X.Y.Z»."
    assert definicion.ruta_servidor_mcp.read_text(encoding="utf-8") == PLANTILLA_SERVIDOR, \
        f"{definicion.id}/servidor_mcp.py debe ser igual al de los demás agentes (no se edita)."


@pytest.mark.parametrize("definicion", DEFINICION, ids=lambda definicion: definicion.id)
def test_las_herramientas_del_agente_existen_y_leen_solo_sus_namespaces(definicion):
    desconocida = definicion.herramienta - set(_TOOL_NAMESPACE)
    assert not desconocida, f"{definicion.id} declara herramientas que no existen: {sorted(desconocida)}"
    for herramienta in definicion.herramienta:
        assert _TOOL_NAMESPACE[herramienta].value in definicion.fuente, \
            f"{definicion.id} usa {herramienta} pero no declara el namespace {_TOOL_NAMESPACE[herramienta].value}."


@pytest.mark.parametrize("definicion", DEFINICION, ids=lambda definicion: definicion.id)
def test_el_servicio_del_agente_sigue_el_estandar_de_nombres(definicion):
    servicio = definicion.carpeta / f"{definicion.id}_service.py"
    assert servicio.is_file(), f"Falta {definicion.id}/{definicion.id}_service.py con la implementación del agente."
    if definicion.id == "analista":
        return  # el Analista es conversacional: su servicio expone run_turn
    clase = [nodo.name for nodo in ast.parse(servicio.read_text(encoding="utf-8")).body if isinstance(nodo, ast.ClassDef)]
    assert any(nombre.endswith("Service") for nombre in clase), \
        f"{servicio.name} debe definir una clase cuyo nombre termine en «Service»."


def test_la_ayuda_describe_a_cada_agente_del_equipo():
    ayuda = (RAIZ / "src" / "data" / "ayudaDocumentacion.js").read_text(encoding="utf-8")
    for definicion in DEFINICION:
        assert f"nombre: '{definicion.nombre}'" in ayuda, \
            f"La Ayuda (src/data/ayudaDocumentacion.js, AGENTES) no describe a «{definicion.nombre}»."


def test_las_skills_para_ia_son_iguales_en_ambas_carpetas():
    """Las guías para herramientas de IA existen en .agents/skills y en .claude/skills, sin diferencias."""
    lista_skill = ("agregar-agente", "agregar-ruta", "estructura-proyecto", "marca-diseno")
    for skill in lista_skill:
        agentes = RAIZ / ".agents" / "skills" / skill / "SKILL.md"
        claude = RAIZ / ".claude" / "skills" / skill / "SKILL.md"
        assert agentes.is_file() and claude.is_file(), f"Falta la skill «{skill}» en .agents/skills o .claude/skills."
        assert agentes.read_text(encoding="utf-8") == claude.read_text(encoding="utf-8"), \
            f"La skill «{skill}» difiere entre .agents/skills y .claude/skills."


def test_cada_intervencion_humana_del_backend_tiene_formulario_en_la_interfaz():
    from typing import get_args

    from agentes.analista.api.routes.workflows import WorkflowInterrupt

    tipo_backend = set(get_args(WorkflowInterrupt.model_fields["kind"].annotation))
    registro = (RAIZ / "src" / "flujo" / "interrupciones.jsx").read_text(encoding="utf-8")
    tipo_interfaz = set(re.findall(r"^  ([a-z_]+): \{$", registro, re.MULTILINE))
    assert tipo_backend == tipo_interfaz, \
        "Cada tipo de interrupción del backend necesita su entrada en src/flujo/interrupciones.jsx."


def test_la_interfaz_no_usa_cuadros_nativos_del_navegador():
    """Las confirmaciones y avisos usan el modal de la aplicación (useConfirmacion), no window.confirm/alert/prompt."""
    patron = re.compile(r"window\.(confirm|alert|prompt)\s*\(")
    infractor = [
        ruta.relative_to(RAIZ).as_posix()
        for ruta in (RAIZ / "src").rglob("*.js*")
        if "__tests__" not in ruta.parts and patron.search(ruta.read_text(encoding="utf-8"))
    ]
    assert not infractor, f"Usa useConfirmacion (src/components/Comun/ConfirmacionComponent.jsx) en: {infractor}"


# --- Marca «Ciruela corporativa» (docs/marca.md) ---------------------------------------------
_HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
_HEX_PERMITIDO = {"#fff", "#ffffff", "#1a1a1a"}


def test_los_colores_de_la_marca_solo_se_definen_en_el_tema():
    """Un color nuevo va como variable en _theme.scss (claro y oscuro), no escrito en un estilo o componente."""
    fuera = []
    for ruta in list((RAIZ / "src").rglob("*.scss")) + list((RAIZ / "src").rglob("*.jsx")):
        relativa = ruta.relative_to(RAIZ).as_posix()
        if relativa in {"src/styles/_theme.scss", "src/styles/_variables.scss"} or "__tests__" in relativa:
            continue
        texto = ruta.read_text(encoding="utf-8")
        for valor in _HEX.findall(texto):
            if valor.lower() not in _HEX_PERMITIDO:
                fuera.append(f"{relativa}: {valor}")
    assert fuera == [], f"Colores fuera de src/styles/_theme.scss (use var(--color-…)): {fuera}"


def test_el_tema_claro_y_el_oscuro_definen_las_mismas_variables():
    tema = (RAIZ / "src" / "styles" / "_theme.scss").read_text(encoding="utf-8")
    claro, _, oscuro = tema.partition(":root[data-theme='dark']")
    variables = lambda bloque: set(re.findall(r"(--[a-z0-9-]+)\s*:", bloque))
    assert variables(claro) == variables(oscuro), "Cada variable de color necesita su par en modo oscuro."


def test_la_tipografia_es_inter_e_ibm_plex_mono():
    """Solo las dos familias de la marca, cargadas en index.html."""
    indice = (RAIZ / "index.html").read_text(encoding="utf-8")
    familias = set(re.findall(r"family=([A-Za-z+]+)", indice))
    assert familias == {"Inter", "IBM+Plex+Mono"}, f"Fuentes fuera de la marca: {familias}"
    for ruta in (RAIZ / "src").rglob("*.scss"):
        for familia in re.findall(r"font-family:\s*['\"]([^'\"]+)['\"]", ruta.read_text(encoding="utf-8")):
            assert familia in {"Inter", "IBM Plex Mono"}, f"{ruta.name} usa la fuente «{familia}»."


def test_cada_opcion_del_menu_tiene_etiqueta_corta_para_movil():
    rutas = (RAIZ / "src" / "config" / "rutas.jsx").read_text(encoding="utf-8")
    for menu in re.findall(r"menu: \{ (etiqueta[^}]*)\}", rutas):
        corta = re.search(r"corta: '([^']+)'", menu)
        assert corta, f"Falta «corta» en el menú: {menu.strip()[:60]}"
        assert len(corta.group(1)) <= 9, f"La etiqueta corta «{corta.group(1)}» supera 9 letras."


def test_las_acciones_de_github_estan_fijadas_por_commit():
    """Un workflow con secretos ejecuta código de terceros: se fija por su commit (SHA), no por una etiqueta
    que alguien podría mover. Para actualizar: el SHA nuevo y la versión en el comentario (`@<sha> # v5`)."""
    for archivo in sorted((RAIZ / ".github" / "workflows").glob("*.yml")):
        for uso in re.findall(r"uses:\s*(\S+)", archivo.read_text(encoding="utf-8")):
            if uso.startswith("./") or uso.startswith("docker://"):
                continue
            assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", uso), (
                f"{archivo.name}: «{uso}» no está fijada por commit. Use `{uso.split('@')[0]}@<sha de 40> # versión`.")


def test_la_regla_del_menu_de_dos_niveles_esta_documentada_y_probada():
    """Ninguna persona ni IA debe agregarle un tercer nivel al menú (docs/arquitectura.md)."""
    arquitectura = (RAIZ / "docs" / "arquitectura.md").read_text(encoding="utf-8")
    assert "### Regla del menú: máximo 2 niveles" in arquitectura
    rutas = (RAIZ / "src" / "config" / "rutas.jsx").read_text(encoding="utf-8")
    assert "export const PROFUNDIDAD_MAXIMA_MENU = 2;" in rutas
    prueba = (RAIZ / "src" / "config" / "__tests__" / "rutas.test.jsx").read_text(encoding="utf-8")
    assert "el menú no pasa de 2 niveles: grupo › opción" in prueba
    skill = (RAIZ / ".claude" / "skills" / "agregar-ruta" / "SKILL.md").read_text(encoding="utf-8")
    assert "máximo 2 niveles" in skill


def test_la_gobernanza_tiene_la_ficha_de_cada_agente_y_su_umbral():
    """Ayuda › Gobernanza (src/data/ayudaGobernanza.js): una ficha por agente, con su umbral de confianza vigente."""
    gobernanza = (RAIZ / "src" / "data" / "ayudaGobernanza.js").read_text(encoding="utf-8")
    for definicion in DEFINICION:
        assert f"nombre: '{definicion.nombre}'" in gobernanza, \
            f"Falta la ficha de «{definicion.nombre}» en Ayuda › Gobernanza (src/data/ayudaGobernanza.js)."
        if definicion.id != "probador":
            umbral = f"{definicion.umbral_confianza:g}".replace(".", ",")
            bloque = gobernanza.split(f"nombre: '{definicion.nombre}'", 1)[1].split("nombre: '", 1)[0]
            assert f"umbral: '{umbral}" in bloque, f"El umbral de «{definicion.nombre}» en la Gobernanza no es {umbral}."


# Pantallas con secciones que no son el detalle de un registro: la Ayuda (temas) y la solicitud de cambio (trámite).
_SECCION_SIN_REGISTRO = {"src/components/Ayuda/AyudaComponent.jsx", "src/components/SolicitudCambio/SolicitudCambioComponent.jsx"}


def test_las_pantallas_de_detalle_empiezan_por_datos_generales():
    """Ver, Editar y Crear (docs/marca.md › Ver, Editar y Crear): «1. Datos generales» es siempre la primera sección."""
    # secciones={[ … ]} o secciones={registro ? [ … ] : []} (PaginaDetalleComponent mientras carga).
    patron = re.compile(r"secciones=\{(?:[\w?.]+ \? )?\[\s*\{\s*id: '([a-z_]+)',\s*titulo: '([^']+)'")
    lista_pantalla = []
    for ruta in (RAIZ / "src").rglob("*.jsx"):
        relativa = ruta.relative_to(RAIZ).as_posix()
        texto = ruta.read_text(encoding="utf-8")
        usa_secciones = "<SeccionesConPestanasComponent" in texto or "<PaginaDetalleComponent" in texto
        if "__tests__" in ruta.parts or relativa.startswith("src/components/Comun/") or relativa in _SECCION_SIN_REGISTRO \
                or not usa_secciones:
            continue
        lista_pantalla.append(relativa)
        encontrado = patron.search(texto)
        assert encontrado, f"{relativa}: declare las secciones en línea, empezando por {{ id: 'datos', titulo: 'Datos generales' }}."
        assert encontrado.groups() == ("datos", "Datos generales"), f"{relativa}: la primera sección debe ser «Datos generales»."
    assert len(lista_pantalla) >= 7, "La prueba no encontró las pantallas de Ver, Editar y Crear."
    historia = (RAIZ / "src" / "components" / "HistoriaUsuario" / "detalle" / "secciones.js").read_text(encoding="utf-8")
    assert re.search(r"\[\s*\{ id: 'datos', titulo: 'Datos generales'", historia), \
        "El detalle de la HU (detalle/secciones.js) debe empezar por «Datos generales»."
    marca = (RAIZ / "docs" / "marca.md").read_text(encoding="utf-8")
    assert "## Ver, Editar y Crear" in marca and "«1. Datos generales» es siempre la primera sección" in marca


# Campos que no usan los componentes comunes, con su motivo.
_CAMPO_PROPIO = {
    "src/components/AsistenteAyuda/AsistenteAyudaComponent.jsx": "caja de mensaje del chat de ayuda",
    "src/components/AsistenteAnalista/PanelAsistenteComponent.jsx": "caja de mensaje del chat del asistente",
    "src/components/AsistenteAnalista/MarkdownAsistenteComponent.jsx": "casilla de solo lectura del texto de un agente",
    "src/components/Habilidad/ListaHabilidadComponent.jsx": "pendiente: Habilidades se ordena después de la presentación",
    "src/components/Habilidad/ModalDetalleHabilidadComponent.jsx": "pendiente: Habilidades se ordena después de la presentación",
}


def test_los_formularios_usan_los_campos_comunes():
    """Texto, área, lista, casilla y archivo se arman con src/components/Comun (etiqueta, ayuda y error accesibles)."""
    patron = re.compile(r"<(input|select|textarea)\b")
    infractor = []
    for ruta in (RAIZ / "src").rglob("*.jsx"):
        relativa = ruta.relative_to(RAIZ).as_posix()
        if "__tests__" in ruta.parts or relativa.startswith("src/components/Comun/") or relativa in _CAMPO_PROPIO:
            continue
        if patron.search(ruta.read_text(encoding="utf-8")):
            infractor.append(relativa)
    assert not infractor, ("Use CampoTexto, AreaTexto, Selector, Casilla o CampoArchivo (src/components/Comun) en: "
                           f"{infractor}")
