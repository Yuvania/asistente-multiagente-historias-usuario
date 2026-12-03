import { useCallback, useState } from 'react';

// Filtros estándar: lo que se escribe (borrador) se aplica con Buscar; Limpiar vuelve a los valores iniciales.
// cambiar('campo') sirve como onChange de un campo de texto o de una lista.
export const useFiltro = (vacio) => {
  const [borrador, setBorrador] = useState(vacio);
  const [filtro, setFiltro] = useState(vacio);
  const cambiar = useCallback((campo) => (evento) => {
    const { value } = evento.target;
    setBorrador((actual) => ({ ...actual, [campo]: value }));
  }, []);
  const buscar = useCallback(() => setFiltro((actual) => ({ ...actual, ...borrador })), [borrador]);
  const limpiar = useCallback(() => {
    setBorrador(vacio);
    setFiltro(vacio);
  }, [vacio]);
  return { borrador, filtro, cambiar, buscar, limpiar, setBorrador };
};
