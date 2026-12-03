import React from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { PaginaDetalleComponent } from '../Comun/PaginaDetalleComponent';
import { useUsuario } from '../../hooks/useUsuario';
import { DatosGeneralesUsuarioComponent, LISTADO_USUARIO, TablaRolUsuarioComponent } from './DatosUsuarioComponent';

// Seguridad › Usuarios › Ver (solo lectura): 1. Datos generales y 2. Roles. Editar está en el listado (lápiz).
export const DetalleUsuarioComponent = () => {
  const { id } = useParams();
  const navegar = useNavigate();
  const { usuario, listaRol, error } = useUsuario(id);

  return (
    <PaginaDetalleComponent
      className="mantenimiento"
      etiqueta="Usuario"
      titulo={usuario?.nombre ?? 'Usuario'}
      onVolver={() => navegar(LISTADO_USUARIO)}
      listo={Boolean(usuario)}
      errorCarga={error}
      textoCargando="Cargando el usuario"
      etiquetaSecciones="Secciones del usuario"
      secciones={usuario ? [
        { id: 'datos', titulo: 'Datos generales', contenido: <DatosGeneralesUsuarioComponent usuario={usuario} /> },
        {
          id: 'roles', titulo: 'Roles', contador: usuario.roles.length,
          contenido: <TablaRolUsuarioComponent listaRol={listaRol} asignado={usuario.roles.map((rol) => rol.id)} />,
        },
      ] : []}
    />
  );
};
