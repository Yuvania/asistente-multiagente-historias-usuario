import React from 'react';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { AreaTextoComponent } from '../Comun/AreaTextoComponent';
import { TarjetaComponent } from '../Comun/TarjetaComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { TablaAsignacionComponent } from '../Comun/TablaAsignacionComponent';
import { fechaCorta } from '../../utils/paginacionHistoria';

export const LISTADO_ROL = '/seguridad/roles';
export const ROL_ADMINISTRADOR = 'Administrador';
export const ROL_VACIO = Object.freeze({ nombre: '', descripcion: '' });

export const auditoriaRol = (rol) => [
  { etiqueta: 'Creado', valor: <span className="codigo">{fechaCorta(rol.creado_en)}</span> },
];

// «1. Datos generales» en Ver: campos de solo lectura.
export const DatosGeneralesRolComponent = ({ rol }) => (
  <section className="card detalle-datos" aria-labelledby="rol-datos-titulo">
    <h2 id="rol-datos-titulo" className="detalle-datos__titulo">Datos generales</h2>
    <dl className="detalle-datos__lista">
      <div className="detalle-datos__campo">
        <dt>Nombre del rol</dt>
        <dd>{rol.nombre}</dd>
      </div>
      <div className="detalle-datos__campo">
        <dt>Estado</dt>
        <dd>
          {rol.activo === false
            ? <InsigniaComponent variant="borrador">Inactivo</InsigniaComponent>
            : <InsigniaComponent variant="aprobada">Activo</InsigniaComponent>}
        </dd>
      </div>
      <div className="detalle-datos__campo">
        <dt>Usuarios con este rol</dt>
        <dd>{rol.usuarios ?? 0}</dd>
      </div>
      <div className="detalle-datos__campo detalle-datos__campo--ancho">
        <dt>Descripción</dt>
        <dd>{rol.descripcion || '—'}</dd>
      </div>
    </dl>
  </section>
);

// «1. Datos generales» en Crear y Editar. El rol Administrador no cambia de nombre.
export const FormularioRolComponent = ({ dato, onCambiar, nombreBloqueado = false }) => {
  const cambiar = (campo) => (evento) => onCambiar({ ...dato, [campo]: evento.target.value });
  return (
    <TarjetaComponent title="Datos generales">
      <CampoTextoComponent id="rol-nombre" label="Nombre del rol" required maxLength={80} value={dato.nombre}
        onChange={cambiar('nombre')} disabled={nombreBloqueado}
        hint={nombreBloqueado ? 'El rol Administrador no se renombra.' : 'Ej. Product Owner'} />
      <AreaTextoComponent id="rol-descripcion" label="Descripción" rows={2} maxLength={300} value={dato.descripcion}
        onChange={cambiar('descripcion')} hint="Para qué sirve el rol, en una frase." />
    </TarjetaComponent>
  );
};

// «2. Acciones»: el catálogo de acciones con su casilla. Sin onAlternar es de solo lectura (Ver).
export const TablaAccionRolComponent = ({ listaAccion, asignado, onAlternar, error }) => (
  <TablaAsignacionComponent
    id="accion-rol"
    etiqueta="Acciones del rol"
    nombreColumna="Nombre de la acción"
    femenino
    lista={listaAccion.map((accion) => ({ id: accion.codigo, nombre: accion.nombre }))}
    asignado={asignado}
    onAlternar={onAlternar}
    error={error}
  />
);
