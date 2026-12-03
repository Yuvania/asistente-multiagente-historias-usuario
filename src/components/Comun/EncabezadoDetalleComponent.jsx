import React from 'react';
import { ArrowLeft } from 'lucide-react';
import { BotonComponent } from './BotonComponent';

// Encabezado de las pantallas Ver, Editar y Crear: qué es y su nombre o código a la izquierda,
// quién lo creó y modificó a la derecha, y Volver. Lo demás va en la sección «1. Datos generales».
// auditoria: [{ etiqueta, valor }] (opcional).
export const EncabezadoDetalleComponent = ({ etiqueta, titulo, codigo = false, auditoria = [], onVolver }) => (
  <header className="detalle-encabezado">
    <div className="detalle-encabezado__principal">
      <span className="detalle-encabezado__etiqueta">{etiqueta}</span>
      <h1 className={codigo ? 'detalle-encabezado__codigo' : 'detalle-encabezado__titulo'}>{titulo}</h1>
    </div>
    {auditoria.length > 0 && (
      <dl className="detalle-encabezado__auditoria">
        {auditoria.map(({ etiqueta: dato, valor }) => (
          <React.Fragment key={dato}>
            <dt>{dato}</dt>
            <dd>{valor}</dd>
          </React.Fragment>
        ))}
      </dl>
    )}
    {onVolver && <BotonComponent variant="secondary" icon={ArrowLeft} onClick={onVolver}>Volver</BotonComponent>}
  </header>
);
