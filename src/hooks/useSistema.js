import { useCallback, useEffect, useState } from 'react';
import { sistemasApi } from '../services/sistemasApi';

// Carga un sistema con sus fuentes (para Ver y Editar) y permite recargarlo después de un cambio.
export const useSistema = (id) => {
  const [sistema, setSistema] = useState(null);
  const [error, setError] = useState('');

  const cargar = useCallback((signal) => sistemasApi.obtener(id, { signal })
    .then((dato) => { setSistema(dato); setError(''); })
    .catch((causa) => {
      if (causa?.name === 'AbortError') return;
      console.warn('No se pudo cargar el sistema', causa?.message);
      setError(causa?.message || 'No se pudo cargar el sistema.');
    }), [id]);

  useEffect(() => {
    const control = new AbortController();
    cargar(control.signal);
    return () => control.abort();
  }, [cargar]);

  return { sistema, error, recargar: () => cargar() };
};
