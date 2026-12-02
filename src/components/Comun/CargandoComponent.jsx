import React from 'react';

/**
 * Indicador de carga de la marca: un anillo morado centrado.
 * - pantallaCompleta: ocupa toda la ventana (al abrir la aplicación, mientras se valida la sesión).
 * - Sin pantallaCompleta: centrado dentro del área de contenido de la pantalla.
 * El texto siempre lo leen los lectores de pantalla; a la vista solo se muestra fuera de la pantalla completa.
 */
export const CargandoComponent = ({ texto = 'Cargando', pantallaCompleta = false }) => (
  <div className={`cargando${pantallaCompleta ? ' cargando--pantalla' : ''}`} role="status" aria-live="polite">
    <span className="cargando__anillo" aria-hidden="true" />
    <span className={pantallaCompleta ? 'sr-only' : 'cargando__texto'}>{texto}</span>
  </div>
);

export default CargandoComponent;
