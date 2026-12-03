import React, { useId } from 'react';

// «1. Datos generales» en Ver: tarjeta de solo lectura. campos: [{ etiqueta, valor, ancho }]; ancho ocupa la fila
// completa (para textos largos); clase se agrega al valor. Un valor vacío se muestra como «—».
export const DatosGeneralesComponent = ({ titulo = 'Datos generales', campos = [], children }) => {
  const id = useId();
  return (
    <section className="card detalle-datos" aria-labelledby={id}>
      <h2 id={id} className="detalle-datos__titulo">{titulo}</h2>
      <dl className="detalle-datos__lista">
        {campos.filter(Boolean).map(({ etiqueta, valor, ancho = false, clase }) => (
          <div key={etiqueta} className={`detalle-datos__campo${ancho ? ' detalle-datos__campo--ancho' : ''}`}>
            <dt>{etiqueta}</dt>
            <dd className={clase}>{valor === '' || valor === null || valor === undefined ? '—' : valor}</dd>
          </div>
        ))}
      </dl>
      {children}
    </section>
  );
};
