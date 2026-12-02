import React from 'react';
import { ArrowLeft } from 'lucide-react';
import { BotonComponent } from '../../Comun/BotonComponent';
import { InsigniaComponent, InsigniaEstadoComponent } from '../../Comun/InsigniaEstadoComponent';
import { estadoVisible, tieneAdenda } from '../../../utils/documentosHu';
import { etiquetaHistoria } from '../../../utils/plantillaHu';
import { etiquetaRevision, numeroRevision } from '../../../utils/revisiones';
import { SIN_IDENTIFICAR } from '../../../utils/usuarioActual';
import { fechaCorta } from '../../../utils/paginacionHistoria';

// Encabezado del detalle (como en KADSI): el número de la HU y quién la creó y modificó. El título, el estado y el
// sistema van en «Datos generales» para no cargar el encabezado. Editar y Solicitar cambio se usan desde el listado;
// descargar y adjuntar documentos, desde la sección Documentos.
export const EncabezadoHistoriaComponent = ({ story, onVolver }) => {
  const revision = numeroRevision(story) > 1 ? ` · ${etiquetaRevision(story)}` : '';
  const creadoPor = story.createdBy || SIN_IDENTIFICAR;
  const modificadoPor = story.updatedBy || story.createdBy || SIN_IDENTIFICAR;
  return (
    <>
      <header className="detalle-encabezado">
        <div className="detalle-encabezado__principal">
          <span className="detalle-encabezado__etiqueta">Historia de usuario</span>
          <h1 className="detalle-encabezado__codigo">{etiquetaHistoria(story)}{revision}</h1>
        </div>
        <dl className="detalle-encabezado__auditoria">
          <dt>Creado por</dt>
          <dd>{creadoPor} · <span className="codigo">{fechaCorta(story.createdAt)}</span></dd>
          <dt>Modificado por</dt>
          <dd>{modificadoPor} · <span className="codigo">{fechaCorta(story.updatedAt || story.createdAt)}</span></dd>
        </dl>
        <BotonComponent variant="secondary" icon={ArrowLeft} onClick={onVolver}>Volver</BotonComponent>
      </header>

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
    </>
  );
};
