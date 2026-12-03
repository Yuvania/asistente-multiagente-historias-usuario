import React from 'react';
import { CampoFormularioComponent, atributoCampo } from './CampoFormularioComponent';

// Campo de texto de una línea (también correo, contraseña, número o fecha con type).
export const CampoTextoComponent = React.forwardRef(({
  label, id, required = false, hint, error, className = '', claseGrupo = '', ...props
}, ref) => (
  <CampoFormularioComponent id={id} label={label} required={required} hint={hint} error={error} className={claseGrupo}>
    <input id={id} ref={ref} className={`input ${className}`.trim()} {...atributoCampo({ id, required, hint, error })} {...props} />
  </CampoFormularioComponent>
));
CampoTextoComponent.displayName = 'CampoTextoComponent';
