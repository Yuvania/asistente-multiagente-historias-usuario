import React from 'react';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { TarjetaComponent } from '../Comun/TarjetaComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { TablaAsignacionComponent } from '../Comun/TablaAsignacionComponent';
import { DatosGeneralesComponent } from '../Comun/DatosGeneralesComponent';
import { CasillaComponent } from '../Comun/CasillaComponent';

export const LISTADO_USUARIO = '/seguridad/usuarios';
export const USUARIO_VACIO = Object.freeze({ usuario: '', nombre: '', clave: '', activo: true });

// «1. Datos generales» en Ver: campos de solo lectura.
export const DatosGeneralesUsuarioComponent = ({ usuario }) => (
  <DatosGeneralesComponent campos={[
    { etiqueta: 'Nombre', valor: usuario.nombre },
    { etiqueta: 'Usuario', valor: usuario.usuario },
    {
      etiqueta: 'Estado',
      valor: usuario.activo
        ? <InsigniaComponent variant="aprobada">Activo</InsigniaComponent>
        : <InsigniaComponent variant="borrador">Inactivo</InsigniaComponent>,
    },
  ]} />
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
        <CasillaComponent id="usuario-activo" checked={dato.activo} label="Usuario activo"
          hint="Si se desactiva, no puede ingresar." onChange={(evento) => onCambiar({ ...dato, activo: evento.target.checked })} />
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
