import React from 'react';
import { InsigniaComponent, InsigniaEstadoComponent } from '../../Comun/InsigniaEstadoComponent';
import { estadoVisible, tieneAdenda } from '../../../utils/documentosHu';

// Sección «1. Datos generales» del detalle de una HU: título, estado, sistema, tipo y fuente.
export const SeccionDatosGeneralesComponent = ({ story }) => (
  <section className="card detalle-datos" aria-labelledby="detalle-datos-titulo">
    <h2 id="detalle-datos-titulo" className="detalle-datos__titulo">Datos generales</h2>
    <dl className="detalle-datos__lista">
      <div className="detalle-datos__campo detalle-datos__campo--ancho">
        <dt>Título</dt>
        <dd>{story.title}</dd>
      </div>
      <div className="detalle-datos__campo">
        <dt>Estado</dt>
        <dd className="detalle-datos__estado">
          <InsigniaEstadoComponent status={estadoVisible(story)} />
          {tieneAdenda(story) && <InsigniaComponent variant="adenda">Con adenda</InsigniaComponent>}
        </dd>
      </div>
      <div className="detalle-datos__campo">
        <dt>Sistema</dt>
        <dd>{story.system || '—'}</dd>
      </div>
      <div className="detalle-datos__campo">
        <dt>Tipo</dt>
        <dd>{story.type || 'General'}</dd>
      </div>
      <div className="detalle-datos__campo">
        <dt>Fuente</dt>
        <dd>{story.infoType || 'Minuta'}</dd>
      </div>
    </dl>
  </section>
);
