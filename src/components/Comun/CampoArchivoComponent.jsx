import React from 'react';
import { CampoFormularioComponent, atributoCampo } from './CampoFormularioComponent';

// Campo para elegir un archivo. onArchivo recibe el archivo elegido (o null).
export const CampoArchivoComponent = ({ id, label = 'Archivo', required = false, hint, error, accept, onArchivo, ...props }) => (
  <CampoFormularioComponent id={id} label={label} required={required} hint={hint} error={error}>
    <input
      id={id}
      type="file"
      className="input"
      accept={accept}
      {...atributoCampo({ id, required, hint, error })}
      onChange={(evento) => onArchivo?.(evento.target.files?.[0] ?? null)}
      {...props}
    />
  </CampoFormularioComponent>
);
