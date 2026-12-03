import React from 'react';
import { DatosGeneralesComponent } from '../../Comun/DatosGeneralesComponent';
import { InsigniaComponent, InsigniaEstadoComponent } from '../../Comun/InsigniaEstadoComponent';
import { estadoVisible, tieneAdenda } from '../../../utils/documentosHu';

// Sección «1. Datos generales» del detalle de una HU: título, estado, sistema, tipo y fuente.
export const SeccionDatosGeneralesComponent = ({ story }) => (
  <DatosGeneralesComponent campos={[
    { etiqueta: 'Título', valor: story.title, ancho: true },
    {
      etiqueta: 'Estado', clase: 'detalle-datos__estado',
      valor: (
        <>
          <InsigniaEstadoComponent status={estadoVisible(story)} />
          {tieneAdenda(story) && <InsigniaComponent variant="adenda">Con adenda</InsigniaComponent>}
        </>
      ),
    },
    { etiqueta: 'Sistema', valor: story.system },
    { etiqueta: 'Tipo', valor: story.type || 'General' },
    { etiqueta: 'Fuente', valor: story.infoType || 'Minuta' },
  ]} />
);
