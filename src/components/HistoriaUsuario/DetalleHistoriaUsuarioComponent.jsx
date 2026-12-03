import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { EVENTO_SINCRONIZADO, getStoryById, updateStory } from '../../utils/storage';
import { bitacoraConEstado } from '../../utils/bitacora';
import { construirReanalisis } from '../../utils/plantillaHu';
import { EncabezadoHistoriaComponent } from './detalle/EncabezadoHistoriaComponent';
import { AvisosHistoriaComponent } from './detalle/AvisosHistoriaComponent';
import { NavegacionSeccionesComponent, idPanel, idPestana } from '../Comun/SeccionesComponent';
import { SeccionDatosGeneralesComponent } from './detalle/SeccionDatosGeneralesComponent';
import { SeccionHistoriaComponent } from './detalle/SeccionHistoriaComponent';
import { SeccionCriteriosComponent } from './detalle/SeccionCriteriosComponent';
import { SeccionPreguntasPendientesComponent } from './detalle/SeccionPreguntasPendientesComponent';
import { SeccionObservacionesComponent } from './detalle/SeccionObservacionesComponent';
import { SeccionRevisionesComponent } from './detalle/SeccionRevisionesComponent';
import { SeccionAnalisisComponent } from './detalle/SeccionAnalisisComponent';
import { SeccionPlantillaComponent } from './detalle/SeccionPlantillaComponent';
import { SeccionDocumentosComponent } from './detalle/SeccionDocumentosComponent';
import { SECCION_INICIAL, construirSecciones, seccionActiva } from './detalle/secciones';
import { ConsumoHistoriaComponent } from '../Metricas/ConsumoHistoriaComponent';
import { useSesion } from '../Sesion/SesionContext';
import { ACCION } from '../../config/acciones';

// Contenedor: carga la HU, decide la navegación y delega cada sección en su componente.
// Todas las secciones quedan montadas (solo se oculta la inactiva) para no perder lo escrito al cambiar de pestaña.
export const DetalleHistoriaUsuarioComponent = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const { puede } = useSesion();
  const [story, setStory] = useState(null);
  const [seccionPedida, setSeccionPedida] = useState(SECCION_INICIAL);

  useEffect(() => {
    const refrescar = () => setStory(getStoryById(id));
    refrescar();
    window.addEventListener(EVENTO_SINCRONIZADO, refrescar);
    return () => window.removeEventListener(EVENTO_SINCRONIZADO, refrescar);
  }, [id]);

  if (!story) {
    return (
      <div>
        <AlertaComponent type="danger" title="Historia no encontrada">
          No se encontró ninguna historia de usuario con el identificador {id}.
        </AlertaComponent>
        <BotonComponent variant="secondary" icon={ArrowLeft} onClick={() => navigate('/historias')}>
          Volver al listado
        </BotonComponent>
      </div>
    );
  }

  const puedeVerConsumo = puede(ACCION.METRICA_VER);
  const secciones = construirSecciones(story, { puedeVerConsumo });
  const activa = seccionActiva(secciones, seccionPedida);
  const contenido = {
    datos: <SeccionDatosGeneralesComponent story={story} />,
    historia: <SeccionHistoriaComponent story={story} />,
    criterios: <SeccionCriteriosComponent story={story} />,
    preguntas: story.pendingQuestions?.length > 0 && (
      <SeccionPreguntasPendientesComponent
        story={story}
        onResponder={() => navigate(`/historias/${story.id}/editar`, { state: { abrirPreguntas: true } })}
      />
    ),
    observaciones: (
      <SeccionObservacionesComponent
        story={story}
        onCambiarEstado={(indice, estado) => {
          const actualizada = updateStory(story.id, { bitacora: bitacoraConEstado(story, indice, estado) });
          if (actualizada) setStory(actualizada);
        }}
      />
    ),
    revisiones: <SeccionRevisionesComponent story={story} />,
    analisis: story.analysis && <SeccionAnalisisComponent story={story} />,
    plantilla: <SeccionPlantillaComponent story={story} />,
    // Una HU nueva no queda vinculada a la original: se abre el asistente vacío.
    documentos: <SeccionDocumentosComponent story={story} onCrearHuNueva={() => navigate('/historias/nueva')} />,
    consumo: puedeVerConsumo && <ConsumoHistoriaComponent historiaId={story.id} />,
  };

  return (
    <div>
      <EncabezadoHistoriaComponent
        story={story}
        onVolver={() => navigate('/historias')}
      />
      <AvisosHistoriaComponent
        story={story}
        onReanalizar={() => navigate('/historias/nueva', { state: { prefill: construirReanalisis(story), reanalizarId: story.id } })}
      />
      <div className="detalle-layout">
        <NavegacionSeccionesComponent secciones={secciones} activa={activa} onSelect={setSeccionPedida} />
        <div className="detalle-contenido">
          {secciones.map((seccion) => (
            <div
              key={seccion.id}
              id={idPanel(seccion.id)}
              role="tabpanel"
              aria-labelledby={idPestana(seccion.id)}
              hidden={seccion.id !== activa}
              className="detalle-panel"
            >
              {contenido[seccion.id]}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
