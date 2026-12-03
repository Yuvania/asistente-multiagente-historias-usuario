import React from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { CargandoComponent } from '../Comun/CargandoComponent';
import { EncabezadoDetalleComponent } from '../Comun/EncabezadoDetalleComponent';
import { SeccionesConPestanasComponent } from '../Comun/SeccionesComponent';
import { useUsuario } from '../../hooks/useUsuario';
import { DatosGeneralesUsuarioComponent, LISTADO_USUARIO, TablaRolUsuarioComponent } from './DatosUsuarioComponent';

// Seguridad › Usuarios › Ver (solo lectura): 1. Datos generales y 2. Roles. Editar está en el listado (lápiz).
export const DetalleUsuarioComponent = () => {
  const { id } = useParams();
  const navegar = useNavigate();
  const { usuario, listaRol, error } = useUsuario(id);
  const volver = () => navegar(LISTADO_USUARIO);

  if (!usuario) {
    return (
      <div className="mantenimiento">
        <EncabezadoDetalleComponent etiqueta="Usuario" titulo="Usuario" onVolver={volver} />
        {error ? <AlertaComponent type="danger" title="No se pudo cargar el usuario">{error}</AlertaComponent>
          : <CargandoComponent texto="Cargando el usuario" />}
      </div>
    );
  }

  return (
    <div className="mantenimiento">
      <EncabezadoDetalleComponent etiqueta="Usuario" titulo={usuario.nombre} onVolver={volver} />
      <SeccionesConPestanasComponent
        etiqueta="Secciones del usuario"
        inicial="datos"
        secciones={[
          { id: 'datos', titulo: 'Datos generales', contenido: <DatosGeneralesUsuarioComponent usuario={usuario} /> },
          {
            id: 'roles', titulo: 'Roles', contador: usuario.roles.length,
            contenido: <TablaRolUsuarioComponent listaRol={listaRol} asignado={usuario.roles.map((rol) => rol.id)} />,
          },
        ]}
      />
    </div>
  );
};
