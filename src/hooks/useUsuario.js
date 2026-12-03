import { useCallback, useEffect, useState } from 'react';
import { mantenimientoApi } from '../services/seguridadApi';

// Carga un usuario (para Ver y Editar) y el catálogo de roles. Sin id (Crear) solo carga los roles.
export const useUsuario = (id) => {
  const [usuario, setUsuario] = useState(null);
  const [listaRol, setListaRol] = useState([]);
  const [error, setError] = useState('');

  const cargar = useCallback(async () => {
    try {
      const [roles, encontrado] = await Promise.all([
        mantenimientoApi.listarRol(),
        id ? mantenimientoApi.obtenerUsuario(id) : Promise.resolve(null),
      ]);
      setListaRol(roles);
      setUsuario(encontrado);
      setError('');
    } catch (causa) {
      console.warn('No se pudo cargar el usuario', causa?.message);
      setError(causa?.message || 'No se pudo cargar el usuario.');
    }
  }, [id]);

  useEffect(() => { cargar(); }, [cargar]);

  return { usuario, listaRol, error, recargar: cargar };
};
