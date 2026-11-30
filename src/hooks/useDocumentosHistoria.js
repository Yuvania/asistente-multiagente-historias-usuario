import { useCallback, useEffect, useState } from 'react';
import { documentosApi } from '../services/documentosApi';
import { sincronizarHistorias } from '../utils/storage';

// Documentos de una HU: la lista, subir, descargar y eliminar. Después de subir o eliminar se vuelve a leer la lista
// y se sincronizan las historias, para que el estado «Firmada» y el indicador de adendas se actualicen en todas partes.
export function useDocumentosHistoria(historiaId) {
  const [datos, setDatos] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');

  const recargar = useCallback(async ({ signal } = {}) => {
    setCargando(true);
    try {
      setDatos(await documentosApi.listar(historiaId, { signal }));
      setError('');
    } catch (causa) {
      if (causa?.name === 'AbortError') return;
      setError(causa?.message || 'No se pudieron consultar los documentos.');
    } finally {
      setCargando(false);
    }
  }, [historiaId]);

  useEffect(() => {
    const control = new AbortController();
    recargar({ signal: control.signal });
    return () => control.abort();
  }, [recargar]);

  const despues = useCallback(async () => {
    await recargar();
    await sincronizarHistorias().catch((causa) => console.warn('No se pudo sincronizar las historias:', causa?.message ?? causa));
  }, [recargar]);

  const subir = useCallback(async (envio) => {
    const documento = await documentosApi.subir(historiaId, envio);
    await despues();
    return documento;
  }, [historiaId, despues]);

  const eliminar = useCallback(async (documento) => {
    await documentosApi.eliminar(historiaId, documento.id);
    await despues();
  }, [historiaId, despues]);

  const descargar = useCallback((documento) => documentosApi.descargar(historiaId, documento), [historiaId]);

  return { datos, cargando, error, recargar, subir, eliminar, descargar };
}
