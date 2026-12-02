import React from 'react';

// Tabla corta de la Ayuda. La primera columna es el encabezado de la fila; en móvil cada fila es una tarjeta
// con la etiqueta de cada dato (estilos de .ayuda-migracion__tabla).
export const TablaAyudaComponent = ({ etiqueta, columnas, filas, claveFila }) => (
  <div className="ayuda-migracion">
    <table className="ayuda-migracion__tabla" aria-label={etiqueta}>
      <thead>
        <tr>{columnas.map(({ titulo }) => <th key={titulo} scope="col">{titulo}</th>)}</tr>
      </thead>
      <tbody>
        {filas.map((fila) => (
          <tr key={fila[claveFila]}>
            {columnas.map(({ titulo, clave, className }, indice) => (indice === 0
              ? <th key={titulo} scope="row" data-etiqueta={titulo} className={className}>{fila[clave]}</th>
              : <td key={titulo} data-etiqueta={titulo} className={className}>{fila[clave]}</td>))}
          </tr>
        ))}
      </tbody>
    </table>
  </div>
);

export default TablaAyudaComponent;
