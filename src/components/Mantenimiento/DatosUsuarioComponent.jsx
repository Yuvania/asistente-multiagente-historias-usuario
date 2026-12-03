import React from 'react';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { TarjetaComponent } from '../Comun/TarjetaComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { TablaAsignacionComponent } from '../Comun/TablaAsignacionComponent';

export const LISTADO_USUARIO = '/seguridad/usuarios';
export const USUARIO_VACIO = Object.freeze({ usuario: '', nombre: '', clave: '', activo: true });

// «1. Datos generales» en Ver: campos de solo lectura.
export const DatosGeneralesUsuarioComponent = ({ usuario }) => (
  <section className="card detalle-datos" aria-labelledby="usuario-datos-titulo">
    <h2 id="usuario-datos-titulo" className="detalle-datos__titulo">Datos generales</h2>
    <dl className="detalle-datos__lista">
      <div className="detalle-datos__campo">
        <dt>Nombre</dt>
        <dd>{usuario.nombre}</dd>
      </div>
      <div className="detalle-datos__campo">
        <dt>Usuario</dt>
        <dd>{usuario.usuario}</dd>
      </div>
      <div className="detalle-datos__campo">
        <dt>Estado</dt>
        <dd>
          {usuario.activo
            ? <InsigniaComponent variant="aprobada">Activo</InsigniaComponent>
            : <InsigniaComponent variant="borrador">Inactivo</InsigniaComponent>}
        </dd>
      </div>
    </dl>
  </section>
);

// «1. Datos generales» en Crear y Editar. Con Microsoft la contraseña la administra Microsoft. Una persona no se
// puede desactivar a sí misma.
export const FormularioUsuarioComponent = ({ dato, onCambiar, esNuevo, conMicrosoft, puedeDesactivar }) => {
  const cambiar = (campo) => (evento) => onCambiar({ ...dato, [campo]: evento.target.value });
  return (
    <TarjetaComponent title="Datos generales">
      <div className="mantenimiento__campos">
        <CampoTextoComponent label="Nombre" id="usuario-nombre" required maxLength={120}
          value={dato.nombre} onChange={cambiar('nombre')} />
        <CampoTextoComponent label="Usuario" id="usuario-usuario" required={esNuevo} disabled={!esNuevo}
          maxLength={60} autoComplete="off" value={dato.usuario} onChange={cambiar('usuario')}
          hint={esNuevo ? 'Letras, números, punto o guion. Ej. ana.mora' : 'El usuario no se cambia.'} />
        {!conMicrosoft && (
          <CampoTextoComponent label={esNuevo ? 'Contraseña' : 'Nueva contraseña'} id="usuario-clave" type="password"
            required={esNuevo} autoComplete="new-password" maxLength={200} value={dato.clave} onChange={cambiar('clave')}
            hint={esNuevo ? 'Al menos 8 caracteres.' : 'Déjela en blanco para no cambiarla.'} />
        )}
      </div>
      {!esNuevo && puedeDesactivar && (
        <label className="mantenimiento__casilla">
          <input type="checkbox" checked={dato.activo}
            onChange={(evento) => onCambiar({ ...dato, activo: evento.target.checked })} />
          <span>Usuario activo (si se desactiva, no puede ingresar)</span>
        </label>
      )}
    </TarjetaComponent>
  );
};

// «2. Roles»: los roles del catálogo con su casilla. Sin onAlternar es de solo lectura (Ver).
export const TablaRolUsuarioComponent = ({ listaRol, asignado, onAlternar, error }) => (
  <TablaAsignacionComponent
    id="rol-usuario"
    etiqueta="Roles del usuario"
    nombreColumna="Nombre del rol"
    lista={listaRol.map((rol) => ({
      id: rol.id, nombre: rol.activo === false ? `${rol.nombre} (inactivo)` : rol.nombre, descripcion: rol.descripcion,
    }))}
    asignado={asignado}
    onAlternar={onAlternar}
    error={error}
  />
);
