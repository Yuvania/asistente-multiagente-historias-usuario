import React from 'react';
import { AyudaErrorCampoComponent, atributoCampo } from './CampoFormularioComponent';

// Casilla de verificación con su texto al lado (y ayuda o error debajo). Para confirmar algo o activar una opción.
export const CasillaComponent = ({ id, label, hint, error, required = false, className = '', ...props }) => (
  <div className={`casilla${className ? ` ${className}` : ''}`}>
    <input id={id} type="checkbox" className="casilla__control" {...atributoCampo({ id, required, hint, error })} {...props} />
    <label htmlFor={id} className="casilla__texto">{label}</label>
    <div className="casilla__nota">
      <AyudaErrorCampoComponent id={id} hint={hint} error={error} />
    </div>
  </div>
);
