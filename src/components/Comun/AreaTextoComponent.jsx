import React from 'react';
import { CampoFormularioComponent, atributoCampo } from './CampoFormularioComponent';

// Campo de texto de varias líneas.
export const AreaTextoComponent = ({
  label, id, required = false, hint, error, rows = 4, className = '', claseGrupo = '', ...props
}) => (
  <CampoFormularioComponent id={id} label={label} required={required} hint={hint} error={error} className={claseGrupo}>
    <textarea id={id} rows={rows} className={`textarea ${className}`.trim()} {...atributoCampo({ id, required, hint, error })} {...props} />
  </CampoFormularioComponent>
);
