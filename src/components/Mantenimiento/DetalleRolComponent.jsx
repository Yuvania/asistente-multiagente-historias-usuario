import React from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { PaginaDetalleComponent } from '../Comun/PaginaDetalleComponent';
import { useRol } from '../../hooks/useRol';
import { DatosGeneralesRolComponent, LISTADO_ROL, TablaAccionRolComponent, auditoriaRol } from './DatosRolComponent';

// Seguridad › Roles › Ver (solo lectura): 1. Datos generales y 2. Acciones. Editar está en el listado (lápiz).
export const DetalleRolComponent = () => {
  const { id } = useParams();
  const navegar = useNavigate();
  const { rol, listaAccion, error } = useRol(id);

  return (
    <PaginaDetalleComponent
      className="mantenimiento"
      etiqueta="Rol"
      titulo={rol?.nombre ?? 'Rol'}
      auditoria={rol ? auditoriaRol(rol) : []}
      onVolver={() => navegar(LISTADO_ROL)}
      listo={Boolean(rol)}
      errorCarga={error}
      textoCargando="Cargando el rol"
      etiquetaSecciones="Secciones del rol"
      secciones={rol ? [
        { id: 'datos', titulo: 'Datos generales', contenido: <DatosGeneralesRolComponent rol={rol} /> },
        {
          id: 'acciones', titulo: 'Acciones', contador: rol.acciones.length,
          contenido: <TablaAccionRolComponent listaAccion={listaAccion} asignado={rol.acciones} />,
        },
      ] : []}
    />
  );
};
