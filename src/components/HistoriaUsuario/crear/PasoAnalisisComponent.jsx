import React from 'react';
import { useAsistenteHistoria } from './AsistenteHistoriaContext';
import { AlertaComponent } from '../../Comun/AlertaComponent';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import { BotonComponent } from '../../Comun/BotonComponent';
import { MarkdownAsistenteComponent } from '../../AsistenteAnalista/MarkdownAsistenteComponent';
import { PlanAgenteComponent } from '../../Comun/PlanAgenteComponent';
import { TarjetaAnalisisComponent } from '../TarjetaAnalisisComponent';
import { TarjetaComponent } from '../../Comun/TarjetaComponent';
import { AvisoSeguridadComponent } from '../../Comun/AvisoSeguridadComponent';
import { AvisoHuParecidaComponent } from './AvisoHuParecidaComponent';

// Vista de un paso del asistente. El estado y las acciones vienen del controlador (useCrearHistoria).
export const PasoAnalisisComponent = () => {
  const {
    agentResponse,
    analysis,
    pendingCount,
    requirementName,
    setActiveStep,
    sources,
  } = useAsistenteHistoria();

  return (
    <div>
      <TarjetaComponent
        title="Paso 2 — Análisis del Agente Analista"
        subtitle="Clasificación de la información en conocida, faltante, supuesta y ambigua."
      >
        {agentResponse?.fuera_de_alcance ? (
          <AlertaComponent type="warning" title="El requerimiento no corresponde al sistema">
            {agentResponse.motivo_fuera_de_alcance || 'El Analista no encontró relación con el sistema elegido.'}
            {' '}El Product Owner decide si la solicitud se cierra o si sí corresponde.
          </AlertaComponent>
        ) : (
          <AlertaComponent type="info" title="Análisis completado">
            El agente analizó <strong>"{requirementName}"</strong>. Es una propuesta: usted decide qué llevar a Negocio.
          </AlertaComponent>
        )}
        <AvisoHuParecidaComponent huParecida={agentResponse?.hu_parecida} />
        <AvisoSeguridadComponent lista={agentResponse?.aviso_seguridad ?? []} />

        <TarjetaAnalisisComponent analysis={analysis} />

        {sources.length > 0 && (
          <p className="paso-analisis__fuente">
            <strong>Fuentes consultadas:</strong>{' '}
            {sources.map((source) => `${source.label} (${source.count})`).join(' · ')}.
            {' '}Las fuentes son simuladas o anonimizadas y deben confirmarse con Negocio.
          </p>
        )}

        {agentResponse?.respuesta_markdown && (
          <details className="desplegable">
            <summary>Ver el resumen completo del agente</summary>
            <div className="desplegable__cuerpo contenido-markdown">
              <MarkdownAsistenteComponent content={agentResponse.respuesta_markdown} />
            </div>
          </details>
        )}
        <PlanAgenteComponent plan={agentResponse?.plan_agente} />
        {agentResponse?.limitaciones?.length > 0 && (
          <ul className="paso-analisis__limitacion">
            {agentResponse.limitaciones.map((item) => <li key={item}>{item}</li>)}
          </ul>
        )}

        <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: '2rem', paddingTop: '1rem', borderTop: '1px solid var(--color-border)' }}>
          <BotonComponent variant="secondary" icon={ArrowLeft} onClick={() => setActiveStep(1)}>
            Atrás
          </BotonComponent>
          <BotonComponent variant="primary" icon={ArrowRight} onClick={() => setActiveStep(3)}>
            Preguntas a Negocio ({pendingCount})
          </BotonComponent>
        </div>
      </TarjetaComponent>
    </div>
  );
};
