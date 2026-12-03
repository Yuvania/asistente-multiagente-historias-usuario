import React from 'react';
import { EncabezadoDetalleComponent } from '../../Comun/EncabezadoDetalleComponent';
import { etiquetaHistoria } from '../../../utils/plantillaHu';
import { etiquetaRevision, numeroRevision } from '../../../utils/revisiones';
import { SIN_IDENTIFICAR } from '../../../utils/usuarioActual';
import { fechaCorta } from '../../../utils/paginacionHistoria';

// Encabezado del detalle: el número de la HU y quién la creó y modificó. El título, el estado y el
// sistema van en la sección «1. Datos generales» para no cargar el encabezado. Editar y Solicitar cambio se usan
// desde el listado; en Ver solo se consulta (y se descarga), y los documentos se adjuntan en Editar › Documentos.
export const EncabezadoHistoriaComponent = ({ story, onVolver, etiqueta = 'Historia de usuario' }) => {
  const revision = numeroRevision(story) > 1 ? ` · ${etiquetaRevision(story)}` : '';
  const creadoPor = story.createdBy || SIN_IDENTIFICAR;
  const modificadoPor = story.updatedBy || story.createdBy || SIN_IDENTIFICAR;
  return (
    <EncabezadoDetalleComponent
      etiqueta={etiqueta}
      titulo={`${etiquetaHistoria(story)}${revision}`}
      codigo
      auditoria={[
        { etiqueta: 'Creado por', valor: <>{creadoPor} · <span className="codigo">{fechaCorta(story.createdAt)}</span></> },
        { etiqueta: 'Modificado por', valor: <>{modificadoPor} · <span className="codigo">{fechaCorta(story.updatedAt || story.createdAt)}</span></> },
      ]}
      onVolver={onVolver}
    />
  );
};
