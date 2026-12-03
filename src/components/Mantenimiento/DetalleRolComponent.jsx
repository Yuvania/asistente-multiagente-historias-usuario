import React from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { CargandoComponent } from '../Comun/CargandoComponent';
import { EncabezadoDetalleComponent } from '../Comun/EncabezadoDetalleComponent';
import { SeccionesConPestanasComponent } from '../Comun/SeccionesComponent';
import { useRol } from '../../hooks/useRol';
import { DatosGeneralesRolComponent, LISTADO_ROL, TablaAccionRolComponent, auditoriaRol } from './DatosRolComponent';

// Seguridad › Roles › Ver (solo lectura): 1. Datos generales y 2. Acciones. Editar está en el listado (lápiz).
export const DetalleRolComponent = () => {
  const { id } = useParams();
  const navegar = useNavigate();
  const { rol, listaAccion, error } = useRol(id);
  const volver = () => navegar(LISTADO_ROL);

  if (!rol) {
    return (
      <div className="mantenimiento">
        <EncabezadoDetalleComponent etiqueta="Rol" titulo="Rol" onVolver={volver} />
        {error ? <AlertaComponent type="danger" title="No se pudo cargar el rol">{error}</AlertaComponent>
          : <CargandoComponent texto="Cargando el rol" />}
      </div>
    );
  }

  return (
    <div className="mantenimiento">
      <EncabezadoDetalleComponent etiqueta="Rol" titulo={rol.nombre} auditoria={auditoriaRol(rol)} onVolver={volver} />
      <SeccionesConPestanasComponent
        etiqueta="Secciones del rol"
        inicial="datos"
        secciones={[
          { id: 'datos', titulo: 'Datos generales', contenido: <DatosGeneralesRolComponent rol={rol} /> },
          {
            id: 'acciones', titulo: 'Acciones', contador: rol.acciones.length,
            contenido: <TablaAccionRolComponent listaAccion={listaAccion} asignado={rol.acciones} />,
          },
        ]}
      />
    </div>
  );
};
