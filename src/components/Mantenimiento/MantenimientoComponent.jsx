import React, { useCallback, useEffect, useState } from 'react';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { mantenimientoApi } from '../../services/seguridadApi';
import { useSesion } from '../Sesion/SesionContext';
import { UsuariosMantenimientoComponent } from './UsuariosMantenimientoComponent';
import { RolesMantenimientoComponent } from './RolesMantenimientoComponent';

// Seguridad: a los usuarios se les asignan o quitan roles y a los roles se les asignan o quitan acciones. Son
// opciones del menú Seguridad (Usuarios y Roles y acciones) que comparten la carga de roles.
// Las acciones salen del catálogo del backend: una acción nueva aparece en el rol sin tocar estas pantallas.
const useSeguridad = () => {
  const { seguridad } = useSesion();
  const [listaRol, setListaRol] = useState([]);
  const [error, setError] = useState('');

  const cargarRol = useCallback(async () => {
    try {
      setListaRol(await mantenimientoApi.listarRol());
    } catch (fallo) {
      console.error('No se pudieron cargar los roles:', fallo);
      setError(fallo?.message || 'No se pudieron cargar los roles.');
    }
  }, []);

  useEffect(() => {
    if (seguridad) cargarRol();
  }, [seguridad, cargarRol]);

  // Sin seguridad activa no hay usuarios ni roles: se explica en lugar de los filtros y la tabla.
  const reemplazo = seguridad ? null : (
    <AlertaComponent type="info" title="La seguridad no está activa en este ambiente">
      En desarrollo local (sin ACCESO_USUARIO y ACCESO_CLAVE) todas las acciones están permitidas y no hay usuarios.
    </AlertaComponent>
  );
  return { listaRol, errorCarga: error, cargarRol, reemplazo };
};

export const MantenimientoUsuariosComponent = () => {
  const { listaRol, errorCarga, reemplazo } = useSeguridad();
  return <UsuariosMantenimientoComponent listaRol={listaRol} errorCarga={errorCarga} reemplazo={reemplazo} />;
};

export const MantenimientoRolesComponent = () => {
  const { listaRol, errorCarga, cargarRol, reemplazo } = useSeguridad();
  return <RolesMantenimientoComponent listaRol={listaRol} errorCarga={errorCarga} reemplazo={reemplazo} alCambiar={cargarRol} />;
};
