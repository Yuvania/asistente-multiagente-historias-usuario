"""FastAPI entry point for the local, loopback-only Analyst backend."""
from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from agentes.analista.api.acceso import credenciales_desde_entorno
from agentes.analista.api.errors import install_error_handlers
from agentes.analista.api.cabeceras import CabecerasSeguridadMiddleware
from agentes.analista.api.estaticos import carpeta_frontend, montar_frontend
from agentes.analista.api.routes.conversations import router as conversations_router
from agentes.analista.api.routes.health import router as health_router
from agentes.analista.api.routes.historias import router as historias_router
from agentes.analista.api.routes.repositorio import router as repositorio_router
from agentes.analista.api.routes.seguridad import router as seguridad_router
from agentes.analista.api.routes.pendientes import router as pendientes_router
from agentes.analista.api.routes.pruebas import router as pruebas_router
from agentes.analista.api.routes.metricas import router as metricas_router
from agentes.analista.api.routes.documentos import router as documentos_router
from agentes.analista.api.routes.sistemas import router as sistemas_router
from agentes.analista.memory.reinicio_datos import aplicar_reinicio, aplicar_reinicio_bitacora
from agentes.sistemas.repositorio_sistema import RepositorioSistema
from agentes.sistemas.sistema_service import SistemaService
from agentes.notificaciones.teams_service import TeamsService
from agentes.analista.api.routes.workflows import router as workflows_router
from agentes.analista.core.conversation_store import ConversationStore
from agentes.analista.core.logging_config import configure_logging
from agentes.analista.core.models import ErrorCode, ErrorDetail
from agentes.analista.core.configuracion_modelo import ConfiguracionAgente
from agentes.analista.core.observability import Observability
from agentes.analista.core.prompt_loader import PromptLoadError, load_prompt
from agentes.analista.core.segundo_plano import SegundoPlanoService
from agentes.analista.core.workflow_graph import WorkflowRuntime
from agentes.analista.memory.repositorio import RepositorioHU
from agentes.conocimiento.sincronizacion import SincronizadorConocimiento
from agentes.pruebas.pruebas_service import PruebasService
from agentes.metricas.metricas_service import MetricasService
from agentes.metricas.observabilidad_service import ObservabilidadService
from agentes.metricas.presupuesto_service import PresupuestoService
from agentes.metricas.registro_consumo import (
    agregar_guardian, agregar_registrador, agregar_registrador_confianza, agregar_registrador_herramienta,
    agregar_registrador_turno, quitar_guardian, quitar_registrador, quitar_registrador_confianza,
    quitar_registrador_herramienta, quitar_registrador_turno,
)
from agentes.metricas.repositorio_consumo import RepositorioConsumo
from agentes.pruebas.repositorio_pruebas import RepositorioPrueba
from agentes.seguridad.clave import FirmaSesion
from agentes.seguridad.entra_service import (
    AUTENTICACION_ENTRA, EntraService, modo_autenticacion,
    configuracion_desde_entorno as configuracion_entra_desde_entorno,
)
from agentes.documentos.almacenamiento_service import almacenamiento_desde_entorno
from agentes.documentos.documento_service import DocumentoService
from agentes.documentos.repositorio_documento import RepositorioDocumento
from agentes.seguridad import bitacora_evento
from agentes.seguridad.repositorio_seguridad import RepositorioSeguridad


logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    settings = ConfiguracionAgente.from_environment()
    try:
        prompt = load_prompt()
    except PromptLoadError as exc:
        raise RuntimeError("El prompt del agente no se puede cargar; el servicio no iniciará.") from exc
    app.state.settings = settings
    app.state.observability = Observability.from_environment()
    app.state.prompt_snapshot = prompt
    app.state.restart_required = False
    app.state.repositorio = RepositorioHU()
    # Aviso por Teams al Product Owner (con TEAMS_WEBHOOK_URL; sin ella no envía nada).
    app.state.teams = TeamsService()
    # Identidad: «local» (usuario y contraseña de la aplicación) o «entra» (Microsoft Entra ID). Con Microsoft,
    # Entra dice quién es la persona y la aplicación sigue decidiendo sus roles y acciones.
    app.state.autenticacion = modo_autenticacion()
    # Seguridad por usuario: siempre con Entra; con contraseñas locales, cuando hay ACCESO_USUARIO y ACCESO_CLAVE
    # (el administrador inicial). Sin nada (desarrollo local) se atiende como usuario local con todas las acciones.
    credenciales = credenciales_desde_entorno()
    app.state.seguridad = None
    secreto = os.environ.get("SESION_SECRETO", "").strip()
    if app.state.autenticacion == AUTENTICACION_ENTRA:
        if not secreto:
            raise RuntimeError("AUTENTICACION=entra necesita SESION_SECRETO para firmar las sesiones.")
        app.state.seguridad = RepositorioSeguridad(app.state.repositorio.motor)
        # Con Entra no se crea un administrador con contraseña: el primero sale de ENTRA_ADMIN_INICIAL_OID.
        app.state.seguridad.inicializar()
        app.state.firma_sesion = FirmaSesion(secreto)
    elif credenciales:
        app.state.seguridad = RepositorioSeguridad(app.state.repositorio.motor)
        app.state.seguridad.inicializar(*credenciales)
        if not secreto:
            # Funciona, pero la misma clave haría dos trabajos y cambiarla cerraría todas las sesiones.
            logger.warning("sesion_secreto_faltante", extra={"event": "sesion_secreto_faltante"})
        app.state.firma_sesion = FirmaSesion(secreto or credenciales[1])
    # Los agentes y el filtro de Azure anotan en la bitácora de seguridad los intentos que detectan.
    bitacora_evento.configurar(app.state.seguridad.anotar if app.state.seguridad is not None else None)
    app.state.entra = None
    if app.state.autenticacion == AUTENTICACION_ENTRA:
        app.state.entra = EntraService(configuracion_entra_desde_entorno())
        logger.info("autenticacion_entra", extra={"event": "autenticacion_entra"})
    # Pruebas automatizadas: corren en GitHub Actions; aquí solo se piden, se siguen y se guarda el resumen.
    app.state.pruebas = PruebasService(RepositorioPrueba(app.state.repositorio.motor))
    # Documentos de la HU (firmada y adendas): en Azure Blob Storage; sin las variables AZURE_STORAGE_* la pantalla explica qué falta.
    app.state.documentos = DocumentoService(app.state.repositorio, RepositorioDocumento(app.state.repositorio.motor),
                                            almacenamiento_desde_entorno())
    # Reinicio de los datos de prueba (REINICIO_DATOS): una sola vez por texto, antes de cargar el conocimiento.
    # Si falla, no se borra nada (una sola transacción) y el servicio arranca igual: el reinicio no es esencial.
    try:
        aplicar_reinicio(app.state.repositorio.motor, almacenamiento=app.state.documentos.almacenamiento)
    except Exception as exc:
        logger.error("reinicio_datos_fallido", extra={"event": "reinicio_datos_fallido", "error": type(exc).__name__})
    # REINICIO_BITACORA: vacía la bitácora de seguridad una sola vez por texto (deja constancia del reinicio).
    try:
        aplicar_reinicio_bitacora(app.state.repositorio.motor)
    except Exception as exc:
        logger.error("reinicio_bitacora_fallido", extra={"event": "reinicio_bitacora_fallido", "error": type(exc).__name__})
    # Sistemas que reciben HU: en una base nueva se registra Matrícula Demo leyendo su código. Las HU aprobadas
    # antes de guardar su sistema lo toman de su formulario, y la copia del código de cada sistema se prepara en
    # segundo plano (el disco se borra al redesplegar): todo sin pasos manuales.
    app.state.sistemas = SistemaService(RepositorioSistema(app.state.repositorio.motor),
                                        resumen_hu=app.state.repositorio.resumen_hu_de_sistema)
    app.state.sistemas.sembrar_matricula()
    try:
        app.state.sistemas.completar_sistema_de_hu(app.state.repositorio)
    except Exception as exc:
        logger.warning("hu_sin_sistema_no_completada", extra={"event": "hu_sin_sistema_no_completada", "error": type(exc).__name__})
    # Revisión automática del código de todos los sistemas: al arrancar y cada 6 horas se revisan los que
    # cumplieron SISTEMA_REVISION_DIAS (15) desde la última revisión.
    app.state.sistemas.iniciar_revision_periodica()
    # Métricas: cada respuesta del modelo se guarda con sus tokens y su costo, asociada a su historia y agente.
    repositorio_consumo = RepositorioConsumo(app.state.repositorio.motor)
    app.state.metricas = MetricasService(
        repositorio_consumo, observability=app.state.observability,
        consumo_prueba=app.state.pruebas.consumo_desde,
    )
    agregar_registrador(app.state.metricas.registrar)
    agregar_registrador_turno(app.state.metricas.registrar_turno)
    agregar_registrador_herramienta(app.state.metricas.registrar_herramienta)
    agregar_registrador_confianza(app.state.metricas.registrar_confianza)
    # Kill-switch financiero: tope de gasto por historia y por mes, revisado antes de cada llamada al modelo.
    app.state.presupuesto = PresupuestoService(repositorio_consumo)
    agregar_guardian(app.state.presupuesto)
    # Observabilidad: latencia por paso, alertas y estado de cada traza (pantalla aparte del consumo).
    app.state.observabilidad = ObservabilidadService(
        repositorio_consumo, app.state.presupuesto, sistema_sin_codigo=app.state.sistemas.sistema_sin_codigo)
    # Carga del conocimiento común (estándares, checklist, lecciones) en Azure AI Search, en segundo plano.
    app.state.sincronizador = SincronizadorConocimiento(repositorio=app.state.repositorio)
    app.state.repositorio.al_cambiar_conocimiento = app.state.sincronizador.programar_repositorio
    app.state.sincronizador.iniciar_en_segundo_plano()
    app.state.workflow_runtime = WorkflowRuntime(
        observability=app.state.observability,
        repository=app.state.repositorio,
        # Los flujos se guardan en la base de datos: se pueden retomar otro día o tras un reinicio.
        persistencia=app.state.repositorio,
        # Antes de los agentes: el código del sistema de la HU disponible y al día.
        preparar_codigo=app.state.sistemas.asegurar_codigo,
    )
    # Agentes en segundo plano: cola de flujos (FLUJOS_SIMULTANEOS) y su avance en vivo.
    app.state.segundo_plano = SegundoPlanoService()
    app.state.workflow_operation_guard = asyncio.Lock()
    app.state.workflow_active_operations = set()
    app.state.store = ConversationStore(
        prompt_version=prompt.version,
        prompt_hash=prompt.sha256,
        ttl_seconds=settings.conversation_ttl_seconds,
        max_conversations=settings.max_conversations,
    )
    await app.state.store.start_cleanup()
    try:
        yield
    finally:
        await app.state.segundo_plano.cerrar()
        quitar_registrador(app.state.metricas.registrar)
        quitar_registrador_turno(app.state.metricas.registrar_turno)
        quitar_registrador_herramienta(app.state.metricas.registrar_herramienta)
        quitar_registrador_confianza(app.state.metricas.registrar_confianza)
        quitar_guardian(app.state.presupuesto)
        await app.state.store.stop_cleanup()
        await app.state.observability.shutdown()


app = FastAPI(
    title="Historias de Usuario — Agente Analista",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)
install_error_handlers(app)
# Cabeceras de seguridad en todas las respuestas y la política de contenido (CSP) en la interfaz.
_carpeta_interfaz = carpeta_frontend()
app.add_middleware(CabecerasSeguridadMiddleware,
                   index_html=_carpeta_interfaz / "index.html" if _carpeta_interfaz else None)
app.include_router(health_router, prefix="/api/analista", tags=["health"])
app.include_router(conversations_router, prefix="/api/analista", tags=["conversations"])
app.include_router(repositorio_router, prefix="/api/analista", tags=["repositorio"])
app.include_router(historias_router, prefix="/api/analista", tags=["historias"])
app.include_router(seguridad_router, prefix="/api/analista", tags=["seguridad"])
app.include_router(pendientes_router, prefix="/api/analista", tags=["pendientes"])
app.include_router(pruebas_router, prefix="/api/analista", tags=["pruebas"])
app.include_router(metricas_router, prefix="/api/analista", tags=["metricas"])
app.include_router(documentos_router, prefix="/api/analista", tags=["documentos"])
app.include_router(sistemas_router, prefix="/api/analista", tags=["sistemas"])
app.include_router(workflows_router, prefix="/api/workflows", tags=["workflows"])

# Publicación en un hosting: la interfaz la sirve el mismo servicio. La API pide sesión por usuario
# (ver agentes/analista/api/sesion.py); la interfaz es pública para poder mostrar el inicio de sesión.
credenciales_desde_entorno()  # con ANALISTA_PUBLICO=1 y sin credenciales, el servicio no inicia
montar_frontend(app)
