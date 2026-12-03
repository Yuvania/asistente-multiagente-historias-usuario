import React from 'react';
import { CampoFormularioComponent, atributoCampo } from './CampoFormularioComponent';

// Lista desplegable. options: [{ value, label }].
export const SelectorComponent = ({
  label, id, required = false, options = [], hint, error, className = '', claseGrupo = '', ...props
}) => (
  <CampoFormularioComponent id={id} label={label} required={required} hint={hint} error={error} className={claseGrupo}>
    <select id={id} className={`select ${className}`.trim()} {...atributoCampo({ id, required, hint, error })} {...props}>
      {options.map((opcion) => (
        <option key={opcion.value} value={opcion.value}>{opcion.label}</option>
      ))}
    </select>
  </CampoFormularioComponent>
);
