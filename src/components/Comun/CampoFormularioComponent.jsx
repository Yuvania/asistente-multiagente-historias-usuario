import React from 'react';

// Base de todo campo de formulario: etiqueta, marca de obligatorio, ayuda y error en un solo lugar.
// Las pantallas no la usan directo: usan CampoTexto, AreaTexto, Selector, Casilla o CampoArchivo.
// atributoCampo da al control lo que necesita un lector de pantalla: obligatorio, inválido y qué texto lo describe.
export const idAyuda = (id) => `${id}-ayuda`;
export const idError = (id) => `${id}-error`;

export const atributoCampo = ({ id, required = false, hint, error }) => {
  const lista = [hint && id ? idAyuda(id) : '', error && id ? idError(id) : ''].filter(Boolean);
  return {
    ...(required ? { 'aria-required': true } : {}),
    ...(error ? { 'aria-invalid': true } : {}),
    ...(lista.length ? { 'aria-describedby': lista.join(' ') } : {}),
  };
};

export const AyudaErrorCampoComponent = ({ id, hint, error }) => (
  <>
    {hint && <p id={id ? idAyuda(id) : undefined} className="form-hint">{hint}</p>}
    {error && <p id={id ? idError(id) : undefined} className="form-hint form-error">{error}</p>}
  </>
);

export const CampoFormularioComponent = ({ id, label, required = false, hint, error, className = '', children }) => (
  <div className={`form-group${className ? ` ${className}` : ''}`}>
    {label && (
      <label htmlFor={id}>
        {label}
        {required && <span className="required">*</span>}
      </label>
    )}
    {children}
    <AyudaErrorCampoComponent id={id} hint={hint} error={error} />
  </div>
);
