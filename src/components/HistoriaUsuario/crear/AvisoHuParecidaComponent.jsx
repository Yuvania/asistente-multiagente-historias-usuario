import React from 'react';
import { Link } from 'react-router-dom';
import { AlertaComponent } from '../../Comun/AlertaComponent';
import { useSesion } from '../../Sesion/SesionContext';
import { ACCION } from '../../../config/acciones';

/**
 * Ya existe una HU aprobada casi igual al requerimiento (la busca el backend por significado).
 * Solo avisa: la persona decide si sigue con una HU nueva o si pide un cambio sobre la existente.
 */
export const AvisoHuParecidaComponent = ({ huParecida }) => {
  const { puede } = useSesion();
  if (!huParecida?.id) return null;
  const nombre = huParecida.codigo || 'Una HU aprobada';
  const similitud = Math.round((huParecida.similitud ?? 0) * 100);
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
