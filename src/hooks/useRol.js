import { useCallback, useEffect, useState } from 'react';
import { mantenimientoApi } from '../services/seguridadApi';

// Carga un rol (para Ver y Editar) y el catálogo de acciones. Sin id (Crear) solo carga las acciones.
export const useRol = (id) => {
  const [rol, setRol] = useState(null);
  const [listaAccion, setListaAccion] = useState([]);
  const [error, setError] = useState('');

  const cargar = useCallback(async () => {
    try {
      const [acciones, roles] = await Promise.all([
        mantenimientoApi.listarAccion(),
        id ? mantenimientoApi.listarRol() : Promise.resolve([]),
      ]);
      setListaAccion(acciones);
      if (id) {
        const encontrado = roles.find((item) => item.id === id);
        if (!encontrado) throw new Error('El rol no existe.');
        setRol(encontrado);
      }
      setError('');
    } catch (causa) {
      console.warn('No se pudo cargar el rol', causa?.message);
      setError(causa?.message || 'No se pudo cargar el rol.');
    }
  }, [id]);

  useEffect(() => { cargar(); }, [cargar]);

  return { rol, listaAccion, error, recargar: cargar };
};
