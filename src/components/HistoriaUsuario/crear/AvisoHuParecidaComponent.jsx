import React from 'react';
import { Link } from 'react-router-dom';
import { AlertaComponent } from '../../Comun/AlertaComponent';
import { useSesion } from '../../Sesion/SesionContext';
import { ACCION } from '../../../config/acciones';

/**
 * Ya existe una HU del mismo sistema casi igual al requerimiento (la busca el backend por significado).
 * Puede estar aprobada o en proceso (otra persona la está redactando). Solo avisa: la persona decide si sigue.
 */
export const AvisoHuParecidaComponent = ({ huParecida }) => {
  const { puede } = useSesion();
  if (!huParecida?.id) return null;
  const similitud = Math.round((huParecida.similitud ?? 0) * 100);
  if (huParecida.estado === 'en_proceso') {
    const nombre = huParecida.codigo || 'Una HU en proceso';
    return (
      <AlertaComponent type="warning" title="Ya se está redactando una HU con este requerimiento">
        <p className="aviso-hu-parecida__texto">
          <span className="codigo">{nombre}</span> «{huParecida.titulo}» dice casi lo mismo ({similitud} % de similitud) y
          {' '}todavía no se aprueba. Retómela para no redactar dos veces lo mismo; si es otra necesidad, siga con el análisis.
        </p>
        <div className="aviso-hu-parecida__accion">
          <Link className="btn btn--outline btn--sm" to={`/historias/nueva?flujo=${encodeURIComponent(huParecida.id)}`}
            target="_blank" rel="noopener noreferrer">
            Abrir la HU en proceso
          </Link>
        </div>
      </AlertaComponent>
    );
  }
  const nombre = huParecida.codigo || 'Una HU aprobada';
  return (
    <AlertaComponent type="warning" title="Ya existe una HU con este requerimiento">
      <p className="aviso-hu-parecida__texto">
        <span className="codigo">{nombre}</span> «{huParecida.titulo}» dice casi lo mismo ({similitud} % de similitud).
        {' '}Si es un cambio a esa HU, pídalo sobre ella para no duplicarla. Si es otra necesidad, siga con el análisis.
      </p>
      <div className="aviso-hu-parecida__accion">
        <Link className="btn btn--outline btn--sm" to={`/historias/${huParecida.id}`} target="_blank" rel="noopener noreferrer">
          Ver {nombre}
        </Link>
        {puede(ACCION.CAMBIO_SOLICITAR) && (
          <Link className="btn btn--outline btn--sm" to={`/historias/${huParecida.id}/solicitar-cambio`}>
            Solicitar un cambio a esa HU
          </Link>
        )}
      </div>
    </AlertaComponent>
  );
};

export default AvisoHuParecidaComponent;
