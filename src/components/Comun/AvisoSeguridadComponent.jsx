import React from 'react';
import { AlertaComponent } from './AlertaComponent';

/**
 * Lo que se pidió y no puede ir en una historia (datos personales reales, claves, el texto interno de los agentes).
 * No se le pregunta a Negocio: se avisa aquí y queda en Seguridad › Bitácora.
 */
export const AvisoSeguridadComponent = ({ lista = [] }) => (lista.length ? (
  <AlertaComponent type="warning" title="Pedidos que no se incluyen en la historia">
    <ul className="aviso-seguridad">
      {lista.map((item) => <li key={item}>{item}</li>)}
    </ul>
    <p className="aviso-seguridad__nota">El intento quedó registrado en Seguridad › Bitácora.</p>
  </AlertaComponent>
) : null);

export default AvisoSeguridadComponent;
