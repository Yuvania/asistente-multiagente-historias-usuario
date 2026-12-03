import React, { useState } from 'react';

// Estándar de las pantallas de detalle: menú de secciones numerado a la izquierda (fila de
// pestañas en el celular) y el contenido de la sección activa a la derecha. «1. Datos generales» es siempre la
// primera sección, en Ver, Editar y Crear (docs/marca.md › Ver, Editar y Crear).
export const idPestana = (id) => `detalle-pestana-${id}`;
export const idPanel = (id) => `detalle-panel-${id}`;

export const NavegacionSeccionesComponent = ({ secciones, activa, onSelect, etiqueta = 'Secciones' }) => (
  <div className="detalle-nav">
    <div role="tablist" aria-label={etiqueta} aria-orientation="vertical" className="detalle-nav__lista">
      {secciones.map((seccion, indice) => (
        <button
          key={seccion.id}
          id={idPestana(seccion.id)}
          type="button"
          role="tab"
          aria-selected={seccion.id === activa}
          aria-controls={idPanel(seccion.id)}
          className={`detalle-nav__item${seccion.id === activa ? ' detalle-nav__item--activa' : ''}`}
          onClick={() => onSelect(seccion.id)}
        >
          <span>{indice + 1}. {seccion.titulo}</span>
          {seccion.contador !== null && seccion.contador !== undefined && (
            <span className="detalle-nav__contador">{seccion.contador}</span>
          )}
        </button>
      ))}
    </div>
  </div>
);

// Menú de secciones con sus paneles. Todos los paneles quedan montados (solo se oculta el inactivo) para no perder
// lo escrito en un formulario al cambiar de sección.
// secciones: [{ id, titulo, contador?, visible?, contenido }]
export const SeccionesConPestanasComponent = ({ secciones, inicial, etiqueta }) => {
  const visibles = secciones.filter((seccion) => seccion.visible !== false);
  const [pedida, setPedida] = useState(inicial);
  const activa = visibles.find((seccion) => seccion.id === pedida)?.id ?? visibles[0]?.id;

  return (
    <div className="detalle-layout">
      <NavegacionSeccionesComponent
        secciones={visibles.map(({ id, titulo, contador }) => ({ id, titulo, contador: contador ?? null }))}
        activa={activa}
        onSelect={setPedida}
        etiqueta={etiqueta}
      />
      <div className="detalle-contenido">
        {visibles.map((seccion) => (
          <div
            key={seccion.id}
            id={idPanel(seccion.id)}
            role="tabpanel"
            aria-labelledby={idPestana(seccion.id)}
            hidden={seccion.id !== activa}
            className="detalle-panel"
          >
            {seccion.contenido}
          </div>
        ))}
      </div>
    </div>
  );
};
