import React from 'react';
import { Search, X } from 'lucide-react';

/**
 * Espacio de filtros estándar: los campos que pase quien lo usa y, centrados debajo, Limpiar y Buscar.
 * Los filtros se aplican al tocar Buscar (o Enter); Limpiar vuelve a los valores iniciales.
 */
export const FiltroBusquedaComponent = ({ etiqueta = 'Filtros', children, onBuscar, onLimpiar, deshabilitado = false }) => (
  <form
    className="filtro-busqueda"
    aria-label={etiqueta}
    onSubmit={(evento) => {
      evento.preventDefault();
      onBuscar?.();
    }}
  >
    <div className="filtro-busqueda__campos">{children}</div>
    <div className="filtro-busqueda__botones">
      <button type="button" className="btn btn--outline btn--md" onClick={onLimpiar} disabled={deshabilitado}>
        <X size={16} aria-hidden="true" /> Limpiar
      </button>
      <button type="submit" className="btn btn--secondary btn--md filtro-busqueda__buscar" disabled={deshabilitado}>
        <Search size={16} aria-hidden="true" /> Buscar
      </button>
    </div>
  </form>
);

export default FiltroBusquedaComponent;
