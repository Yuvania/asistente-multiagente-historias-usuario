import React from 'react';
import { PlusCircle } from 'lucide-react';
import { AlertaComponent } from './AlertaComponent';
import { BotonComponent } from './BotonComponent';
import { FiltroBusquedaComponent } from './FiltroBusquedaComponent';
import { TituloPaginaComponent } from './TituloPaginaComponent';

// Pantalla de listado estándar, en este orden: título con «Crear» a la derecha, lo propio de la pantalla (antes),
// aviso de éxito, error, filtros (Limpiar y Buscar) y la tabla (children). Cada pantalla solo pone sus campos de
// filtro y sus columnas. reemplazo: si viene, se muestra en lugar de filtros y tabla (por ejemplo, la seguridad
// no está activa en el ambiente).
export const PaginaListadoComponent = ({
  titulo, descripcion, onCrear, antes = null, aviso = '', error = '', etiquetaFiltro, filtro, campos = null,
  reemplazo = null, className = '', children,
}) => (
  <div className={`pagina-listado${className ? ` ${className}` : ''}`}>
    <TituloPaginaComponent
      title={titulo}
      description={descripcion}
      action={onCrear && <BotonComponent variant="primary" icon={PlusCircle} onClick={onCrear}>Crear</BotonComponent>}
    />
    {reemplazo ?? (
      <>
        {antes}
        {aviso && <AlertaComponent type="success" title="Listo">{aviso}</AlertaComponent>}
        {error && <AlertaComponent type="danger" title="No se pudo completar">{error}</AlertaComponent>}
        {campos && (
          <FiltroBusquedaComponent etiqueta={etiquetaFiltro} onBuscar={filtro?.buscar} onLimpiar={filtro?.limpiar}>
            {campos}
          </FiltroBusquedaComponent>
        )}
        {children}
      </>
    )}
  </div>
);
