import React from 'react';
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight } from 'lucide-react';
import { CargandoComponent } from './CargandoComponent';

export const CANTIDAD_POR_PAGINA = Object.freeze([10, 25, 50, 100]);
const MAXIMO_BOTON = 5;

// Números de página visibles: una ventana de 5 alrededor de la actual (como la tabla de KADSI).
export function ventanaPagina(paginaActual, cantidadPaginas, maximo = MAXIMO_BOTON) {
  if (cantidadPaginas <= maximo) return Array.from({ length: cantidadPaginas }, (_, i) => i + 1);
  const mitad = Math.floor(maximo / 2);
  let inicio = Math.max(1, paginaActual - mitad);
  inicio = Math.min(inicio, cantidadPaginas - maximo + 1);
  return Array.from({ length: maximo }, (_, i) => inicio + i);
}

/**
 * Tabla paginada reutilizable (Historias, Roles, Sistemas, Acciones de un rol…).
 *
 * - columnas: [{ titulo, clave, render?(registro), className? }]. Sin render se muestra registro[clave].
 * - registros: las filas de la página actual.
 * - paginaInfo: { paginaActual, cantidadPorPagina, cantidadPaginas, total }.
 * - onCambiarPagina(numero) y onCambiarCantidad(cantidad): la página la pide quien usa la tabla (servidor o lista local).
 */
export const TablaPaginadaComponent = ({
  etiqueta,
  columnas,
  registros = [],
  paginaInfo,
  onCambiarPagina,
  onCambiarCantidad,
  cargando = false,
  mensajeVacio = 'No hay registros que coincidan con los filtros.',
  claveRegistro = (registro) => registro.id,
}) => {
  const info = {
    paginaActual: 1, cantidadPorPagina: CANTIDAD_POR_PAGINA[0], cantidadPaginas: 1, total: registros.length, ...paginaInfo,
  };
  const desde = info.total === 0 ? 0 : (info.paginaActual - 1) * info.cantidadPorPagina + 1;
  const hasta = Math.min(info.total, info.paginaActual * info.cantidadPorPagina);
  const esPrimera = info.paginaActual <= 1;
  const esUltima = info.paginaActual >= info.cantidadPaginas;
  const ir = (numero) => {
    if (numero >= 1 && numero <= info.cantidadPaginas && numero !== info.paginaActual) onCambiarPagina?.(numero);
  };

  return (
    <section className="tabla-paginada" aria-label={etiqueta}>
      <div className="tabla-paginada__barra">
        <label className="tabla-paginada__cantidad">
          <select
            className="select"
            value={info.cantidadPorPagina}
            onChange={(evento) => onCambiarCantidad?.(Number(evento.target.value))}
          >
            {CANTIDAD_POR_PAGINA.map((cantidad) => <option key={cantidad} value={cantidad}>{cantidad}</option>)}
          </select>
          registros por página
        </label>
      </div>
      <div className="tabla-paginada__envoltura">
        <table className="tabla-paginada__tabla">
          <caption className="sr-only">{etiqueta}</caption>
          <thead>
            <tr>
              {columnas.map((columna) => <th key={columna.titulo} scope="col" className={columna.className}>{columna.titulo}</th>)}
            </tr>
          </thead>
          <tbody>
            {cargando && (
              <tr><td colSpan={columnas.length}><CargandoComponent texto="Cargando registros" /></td></tr>
            )}
            {!cargando && registros.length === 0 && (
              <tr><td colSpan={columnas.length} className="tabla-paginada__vacio">{mensajeVacio}</td></tr>
            )}
            {!cargando && registros.map((registro) => (
              <tr key={claveRegistro(registro)}>
                {columnas.map((columna) => (
                  <td key={columna.titulo} className={columna.className}>
                    {columna.render ? columna.render(registro) : registro[columna.clave]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <nav className="tabla-paginada__pie" aria-label={`Paginación de ${etiqueta}`}>
        <p className="tabla-paginada__resumen">
          Mostrando {desde}–{hasta} de {info.total} · Página {info.paginaActual} de {info.cantidadPaginas}
        </p>
        <div className="tabla-paginada__paginas">
          <button type="button" className="tabla-paginada__boton" aria-label="Primera página" disabled={esPrimera} onClick={() => ir(1)}>
            <ChevronsLeft size={16} aria-hidden="true" />
          </button>
          <button type="button" className="tabla-paginada__boton" aria-label="Página anterior" disabled={esPrimera} onClick={() => ir(info.paginaActual - 1)}>
            <ChevronLeft size={16} aria-hidden="true" />
          </button>
          {ventanaPagina(info.paginaActual, info.cantidadPaginas).map((numero) => (
            <button
              key={numero}
              type="button"
              className={`tabla-paginada__boton ${numero === info.paginaActual ? 'tabla-paginada__boton--actual' : ''}`}
              aria-current={numero === info.paginaActual ? 'page' : undefined}
              aria-label={`Página ${numero}`}
              onClick={() => ir(numero)}
            >
              {numero}
            </button>
          ))}
          <button type="button" className="tabla-paginada__boton" aria-label="Página siguiente" disabled={esUltima} onClick={() => ir(info.paginaActual + 1)}>
            <ChevronRight size={16} aria-hidden="true" />
          </button>
          <button type="button" className="tabla-paginada__boton" aria-label="Última página" disabled={esUltima} onClick={() => ir(info.cantidadPaginas)}>
            <ChevronsRight size={16} aria-hidden="true" />
          </button>
        </div>
      </nav>
    </section>
  );
};

export default TablaPaginadaComponent;
