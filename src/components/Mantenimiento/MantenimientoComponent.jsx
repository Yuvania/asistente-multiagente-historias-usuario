import React, { useCallback, useEffect, useState } from 'react';
import { TituloPaginaComponent } from '../Comun/TituloPaginaComponent';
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
    if (!seguridad) return;
    cargarRol();
  }, [seguridad, cargarRol]);

  return { seguridad, listaRol, error, cargarRol };
};

const PaginaSeguridad = ({ titulo, descripcion, children, seguridad, error }) => (
  <div>
    <TituloPaginaComponent title={titulo} description={descripcion} />
    {!seguridad ? (
      <AlertaComponent type="info" title="La seguridad no está activa en este ambiente">
        En desarrollo local (sin ACCESO_USUARIO y ACCESO_CLAVE) todas las acciones están permitidas y no hay usuarios.
      </AlertaComponent>
    ) : (
      <>
        {error && <AlertaComponent type="danger" title="No se pudo cargar">{error}</AlertaComponent>}
        {children}
      </>
    )}
  </div>
);

export const MantenimientoUsuariosComponent = () => {
  const { seguridad, listaRol, error } = useSeguridad();
  return (
    <PaginaSeguridad titulo="Usuarios" descripcion="Busque a una persona para ver o editar sus datos y sus roles."
      seguridad={seguridad} error={error}>
      <UsuariosMantenimientoComponent listaRol={listaRol} />
    </PaginaSeguridad>
  );
};

export const MantenimientoRolesComponent = () => {
  const { seguridad, listaRol, error, cargarRol } = useSeguridad();
  return (
    <PaginaSeguridad titulo="Roles y acciones" descripcion="Cree roles y asígneles acciones. Un rol inactivo deja de dar sus acciones."
      seguridad={seguridad} error={error}>
      <RolesMantenimientoComponent listaRol={listaRol} alCambiar={cargarRol} />
    </PaginaSeguridad>
  );
};
