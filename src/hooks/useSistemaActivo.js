import { useEffect, useState } from 'react';
import { sistemasApi } from '../services/sistemasApi';

// Nombres de los sistemas publicados en Mantenimiento › Sistemas: son las opciones del campo «Sistema» de una HU.
export function useSistemaActivo() {
  const [listaSistema, setListaSistema] = useState([]);
  const [cargando, setCargando] = useState(true);

  useEffect(() => {
    const control = new AbortController();
    Promise.resolve()
      .then(() => sistemasApi.listarActivo({ signal: control.signal }))
      .then((respuesta) => setListaSistema(respuesta?.sistemas ?? []))
      .catch((error) => {
        if (error?.name !== 'AbortError') console.warn('No se pudieron cargar los sistemas activos', error?.message);
      })
      .finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, []);

  return { listaSistema, listaNombre: listaSistema.map((item) => item.nombre), cargando };
}
