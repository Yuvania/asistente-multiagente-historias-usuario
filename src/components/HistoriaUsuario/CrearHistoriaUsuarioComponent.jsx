import React from 'react';
import { useLocation } from 'react-router-dom';
import { TituloPaginaComponent } from '../Comun/TituloPaginaComponent';
import { PasosComponent } from '../Comun/PasosComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { borrarBorrador } from '../../utils/borradorAsistente';
import { etiquetaRevision, numeroRevision } from '../../utils/revisiones';
import { RotateCcw, X } from 'lucide-react';
import { useCrearHistoria } from './crear/useCrearHistoria';
import { AvanceAgentesComponent } from './crear/AvanceAgentesComponent';
import { AsistenteHistoriaContext } from './crear/AsistenteHistoriaContext';
import { LISTA_PASO, pasoPorId } from './crear/pasosAsistente';
import { PASO } from './crear/constantesAsistente';
import { WorkflowInterruptionForm } from '../Comun/WorkflowInterruptionForm';
import { CODIGO_CONTENIDO_BLOQUEADO } from '../../utils/codigoError';
import '../Comun/workflow-panels.scss';

// Asistente para crear una historia (capas):
// - Controlador: crear/useCrearHistoria.js (estado, efectos y acciones del flujo).
// - Vistas: un componente por paso en crear/Paso*Component.jsx, registrados en crear/pasosAsistente.js.
// - Este componente solo arma la página: avisos generales, indicador de pasos y el paso activo.
const CrearHistoriaUsuarioContenido = () => {
  const asistente = useCrearHistoria();
  const {
    activeStep,
    agent,
    agentError,
    borradorRecuperado,
    failedMessage,
    guardado,
    handleRetryAgent,
    historiaOrigen,
    isGeneratingStory,
    isProcessing,
    navigate,
    pendingCount,
    refreshWorkflow,
    reintentarFlujo,
    retomando,
    setActiveStep,
    setBorradorRecuperado,
    setFormError,
    startFreshWorkflow,
    workflowBusy,
    avanceFlujo,
    workflowError,
    workflowErrorStatus,
    workflowResponse,
    resumeWorkflowInterrupt,
    workflowErrorCode,
    setWorkflowResponse,
    setWorkflowError,
  } = asistente;
  // Kill-switch financiero: reintentar no sirve (el tope sigue alcanzado); se ofrece terminar a mano.
  const topeGasto = workflowErrorCode === 'PRESUPUESTO_AGOTADO';
  // El filtro de seguridad bloqueó el texto: hay que corregirlo; ni reintentar ni el modo manual sirven.
  const bloqueado = workflowErrorCode === CODIGO_CONTENIDO_BLOQUEADO;
  const PasoActivoComponent = pasoPorId(activeStep)?.Componente;

  return (
    <AsistenteHistoriaContext.Provider value={asistente}>
      <div>
        <TituloPaginaComponent
          title="Creación de Historia de Usuario"
          description="Flujo asistido por IA para el análisis y estructuración de historias de usuario."
        />

        {historiaOrigen && (
          <AlertaComponent type="info" title={`Revisión de ${historiaOrigen.number || 'la HU'}: pasará de ${etiquetaRevision(historiaOrigen)} a Rev. ${numeroRevision(historiaOrigen) + 1}`}>
            Es la misma historia, con el mismo código. Al aprobarla reemplaza a la versión vigente y la anterior queda en el historial de revisiones. Si sale sin aprobar, la versión vigente no cambia.
          </AlertaComponent>
        )}

        <PasosComponent
          steps={LISTA_PASO.map(({ id, etiqueta }) => ({ id, label: etiqueta }))}
          activeStep={activeStep}
          onStepClick={(step) => {
            if ((workflowResponse?.interrupt?.kind === 'business_answers' || (!workflowResponse && pendingCount > 0)) && step > PASO.PREGUNTAS) {
              setFormError('No avance con preguntas de Negocio pendientes; respóndalas y reanude el flujo.');
              return;
            }
            if (workflowResponse && step >= PASO.HISTORIA && !workflowResponse.results?.story) {
              setFormError('El flujo todavía no ha generado la historia.');
              return;
            }
            setFormError('');
            setActiveStep(step);
          }}
        />

        {workflowResponse && (
          <AlertaComponent type="info" title={guardado?.persistente ? 'El avance se guarda automáticamente' : 'Flujo activo'}>
            {guardado?.persistente
              ? 'Cada vez que el flujo espera una respuesta queda guardado. Puede salir y retomarlo otro día desde Historias de Usuario → En proceso.'
              : 'Este flujo vive mientras el servicio esté activo; si se reinicia, hay que iniciar uno nuevo.'}
            <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.6rem', flexWrap: 'wrap' }}>
              <BotonComponent variant="secondary" onClick={refreshWorkflow} disabled={workflowBusy}>Consultar estado</BotonComponent>
              {guardado?.reintentable && !topeGasto && (
                <BotonComponent variant="primary" icon={RotateCcw} onClick={reintentarFlujo} disabled={workflowBusy}>Reintentar el paso que falló</BotonComponent>
              )}
              <BotonComponent variant="secondary" onClick={startFreshWorkflow} disabled={workflowBusy}>Iniciar un flujo nuevo</BotonComponent>
            </div>
          </AlertaComponent>
        )}
        {workflowError && (
          <AlertaComponent
            type={workflowErrorStatus === 404 || topeGasto || bloqueado ? 'warning' : 'danger'}
            title={tituloErrorFlujo({ topeGasto, bloqueado, status: workflowErrorStatus })}
          >
            {workflowError}
            {!workflowResponse && !bloqueado && <p>Puede seguir con el flujo manual del Analista existente. Una HU manual no se combinará con una aprobación del workflow.</p>}
            {workflowResponse && workflowErrorStatus === 404 && <p>El flujo no se encontró. Inicie uno nuevo para continuar.</p>}
            {workflowResponse && guardado?.reintentable && !topeGasto && <p>El avance anterior quedó guardado. Use «Reintentar el paso que falló».</p>}
            {workflowResponse && topeGasto && (
              <div style={{ marginTop: '0.6rem' }}>
                <BotonComponent
                  variant="secondary"
                  onClick={() => {
                    setWorkflowResponse(null);
                    setWorkflowError('Se detuvo el flujo por el tope de gasto. Continúe la historia en modo manual.');
                  }}
                  disabled={workflowBusy}
                >
                  Terminar la historia en modo manual
                </BotonComponent>
              </div>
            )}
            {!workflowResponse && !bloqueado && (
              <div style={{ marginTop: '0.6rem' }}>
                <BotonComponent variant="secondary" onClick={startFreshWorkflow} disabled={workflowBusy}>Reintentar con un workflow nuevo</BotonComponent>
              </div>
            )}
          </AlertaComponent>
        )}
        {retomando && (
          <AlertaComponent type="info" title="Retomando la HU en proceso">Cargando el avance guardado…</AlertaComponent>
        )}

        {borradorRecuperado && (
          <AlertaComponent type="info" title="Se recuperó su borrador">
            Continúa donde se quedó. Su avance se guarda solo en este navegador mientras escribe.
            <div style={{ marginTop: '0.5rem' }}>
              <BotonComponent
                variant="secondary"
                onClick={() => {
                  borrarBorrador();
                  setBorradorRecuperado(false);
                  navigate('/historias/nueva', { replace: true, state: { reiniciar: Date.now() } });
                }}
              >
                Descartar borrador y empezar de nuevo
              </BotonComponent>
            </div>
          </AlertaComponent>
        )}

        {/* Carga: el Analista y el Asesor (pasos 1-3), el Redactor-Revisor o el borrador del modo manual */}
        {isProcessing && (
          <div className="ai-loader" role="status" aria-live="polite">
            <div className="ai-loader__spinner"></div>
            <p className="ai-loader__text">
              {isGeneratingStory
                ? 'Generando el borrador de la Historia de Usuario...'
                : activeStep === PASO.PREGUNTAS
                  ? 'El Analista revisa las respuestas; si ya no quedan vacíos, el Redactor-Revisor escribe y revisa la historia...'
                  : activeStep >= PASO.HISTORIA
                    ? 'El flujo continúa con la decisión indicada...'
                    : workflowResponse || activeStep === PASO.REQUERIMIENTO
                      ? 'El Agente Analista analiza el requerimiento y el Asesor Técnico revisa qué otras funciones afecta el cambio...'
                      : 'El Agente Analista está analizando el requerimiento...'}
            </p>
            {workflowBusy && avanceFlujo.length > 0 ? (
              <AvanceAgentesComponent eventos={avanceFlujo} onSalir={() => navigate('/historias')} />
            ) : (
              <p className="ai-loader__subtext">
                {isGeneratingStory
                  ? 'Borrador del modo manual (sin el flujo de agentes).'
                  : workflowResponse
                    ? 'Puede tardar varios minutos. Si sale de la página, el avance anterior queda guardado.'
                    : 'Consulta glosario, HU similares, estándares y checklist. Puede tardar unos minutos.'}
              </p>
            )}
            {agent.isProcessing && (
              <BotonComponent variant="secondary" icon={X} onClick={agent.cancelTurn}>
                Cancelar
              </BotonComponent>
            )}
          </div>
        )}

        {!isProcessing && activeStep <= 3 && agent.backendConnection === 'disconnected' && (
          <AlertaComponent type="danger" title="El agente no responde">
            No se pudo conectar con el backend del Agente Analista. Verifique que el backend (FastAPI) esté iniciado.
            <div style={{ marginTop: '0.75rem' }}>
              <BotonComponent variant="secondary" icon={RotateCcw} onClick={() => agent.refreshHealth()}>
                Reintentar conexión
              </BotonComponent>
            </div>
          </AlertaComponent>
        )}

        {!isProcessing && activeStep <= 3 && agent.backendConnection !== 'disconnected' && agentError && !workflowResponse && !bloqueado && (
          <AlertaComponent type="danger" title="No se pudo completar el análisis">
            {agentError}
            {failedMessage?.retryAt && (
              <p style={{ marginTop: '0.4rem' }}>Podrá reintentar a partir de {new Date(failedMessage.retryAt).toLocaleString('es-CR')}.</p>
            )}
            {failedMessage && (
              <div style={{ marginTop: '0.75rem' }}>
                <BotonComponent variant="secondary" icon={RotateCcw} onClick={handleRetryAgent}>
                  Reintentar
                </BotonComponent>
              </div>
            )}
          </AlertaComponent>
        )}

        {/* Baja confianza o requerimiento fuera de alcance: el flujo se detuvo y espera a la persona. */}
        {!isProcessing && ['baja_confianza', 'fuera_de_alcance'].includes(workflowResponse?.interrupt?.kind) && (
          <WorkflowInterruptionForm interrupt={workflowResponse.interrupt} onResume={resumeWorkflowInterrupt} busy={workflowBusy} />
        )}

        {!isProcessing && (
          <>
            {PasoActivoComponent && <PasoActivoComponent />}
          </>
        )}
      </div>
    </AsistenteHistoriaContext.Provider>
  );
};

// Al descartar el borrador se cambia la clave para que el asistente empiece desde cero.
const tituloErrorFlujo = ({ topeGasto, bloqueado, status }) => {
  if (topeGasto) return 'Se alcanzó el tope de gasto';
  if (bloqueado) return 'Texto bloqueado por seguridad';
  return status ? `Workflow: HTTP ${status}` : 'Workflow no disponible';
};

export const CrearHistoriaUsuarioComponent = () => {
  const ubicacion = useLocation();
  return <CrearHistoriaUsuarioContenido key={ubicacion.state?.reiniciar ?? 'inicio'} />;
};
