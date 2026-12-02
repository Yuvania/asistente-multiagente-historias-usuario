import { useEffect, useMemo, useState } from 'react';
import { CANTIDAD_POR_PAGINA } from '../components/Comun/TablaPaginadaComponent';

/**
 * Paginación de una lista que ya está en memoria (roles, sistemas, acciones de un rol): devuelve la página actual
 * y lo que necesita TablaPaginadaComponent. Si la lista cambia (por ejemplo, al filtrar), vuelve a la página 1.
 */
export const usePaginacionLocal = (lista = [], cantidadInicial = CANTIDAD_POR_PAGINA[0]) => {
  const [paginaActual, setPaginaActual] = useState(1);
  const [cantidadPorPagina, setCantidadPorPagina] = useState(cantidadInicial);

  useEffect(() => {
    setPaginaActual(1);
  }, [lista]);

  const cantidadPaginas = Math.max(1, Math.ceil(lista.length / cantidadPorPagina));
  const pagina = Math.min(paginaActual, cantidadPaginas);
  const registros = useMemo(
    () => lista.slice((pagina - 1) * cantidadPorPagina, pagina * cantidadPorPagina),
    [lista, pagina, cantidadPorPagina],
  );

  return {
    registros,
    paginaInfo: { paginaActual: pagina, cantidadPorPagina, cantidadPaginas, total: lista.length },
    cambiarPagina: setPaginaActual,
    cambiarCantidad: (cantidad) => {
      setCantidadPorPagina(cantidad);
      setPaginaActual(1);
    },
  };
};
