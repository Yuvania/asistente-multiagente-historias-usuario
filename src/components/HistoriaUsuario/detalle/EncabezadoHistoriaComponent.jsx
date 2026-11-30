import React from 'react';
import { ArrowLeft } from 'lucide-react';
import { TituloPaginaComponent } from '../../Comun/TituloPaginaComponent';
import { BotonComponent } from '../../Comun/BotonComponent';
import { InsigniaComponent, InsigniaEstadoComponent } from '../../Comun/InsigniaEstadoComponent';
import { estadoVisible, tieneAdenda } from '../../../utils/documentosHu';
import { etiquetaHistoria } from '../../../utils/plantillaHu';
import { etiquetaRevision, numeroRevision } from '../../../utils/revisiones';
import { SIN_IDENTIFICAR } from '../../../utils/usuarioActual';

// Título y estado de la HU. Editar y Solicitar cambio se usan desde el listado; descargar y adjuntar la HU firmada o
// una adenda, desde la sección Documentos del detalle (una HU puede tener varios archivos).
export const EncabezadoHistoriaComponent = ({ story, onVolver }) => (
  <>
    <TituloPaginaComponent
      title={`${etiquetaHistoria(story)}${numeroRevision(story) > 1 ? ` · ${etiquetaRevision(story)}` : ''} — ${story.title}`}
      description={`Creada por ${story.createdBy || SIN_IDENTIFICAR} el ${story.createdAt} | Modificada por ${story.updatedBy || story.createdBy || SIN_IDENTIFICAR} el ${story.updatedAt || story.createdAt} | Tipo: ${story.type || 'General'}`}
      action={
        <div className="page-title__actions">
          <BotonComponent variant="secondary" icon={ArrowLeft} onClick={onVolver}>Volver</BotonComponent>
        </div>
      }
    />
    <div className="detalle-estado">
      <InsigniaEstadoComponent status={estadoVisible(story)} />
      {tieneAdenda(story) && <InsigniaComponent variant="adenda">Con adenda</InsigniaComponent>}
      <span>Última actualización: <strong>{story.updatedAt}</strong></span>
      <span className="detalle-estado__fuente">Fuente: <strong>{story.infoType || 'Minuta'}</strong></span>
    </div>
  </>
);
