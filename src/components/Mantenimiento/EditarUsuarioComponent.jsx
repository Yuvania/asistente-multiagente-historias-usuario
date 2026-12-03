import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { PaginaDetalleComponent } from '../Comun/PaginaDetalleComponent';
import { useConfirmacion } from '../Comun/ConfirmacionComponent';
import { useUsuario } from '../../hooks/useUsuario';
import { mantenimientoApi } from '../../services/seguridadApi';
import { useSesion } from '../Sesion/SesionContext';
import {
  FormularioUsuarioComponent, LISTADO_USUARIO, TablaRolUsuarioComponent, USUARIO_VACIO,
} from './DatosUsuarioComponent';

const FORMULARIO = 'formulario-usuario';

// Seguridad › Usuarios › Editar y Crear: las mismas secciones que Ver, editables.
// - Editar: «Guardar» guarda los datos generales; un rol se asigna o se quita de una vez al marcar su casilla
//   (quitarlo pide confirmación).
// - Crear: todo, roles incluidos, se guarda al presionar Guardar.
export const EditarUsuarioComponent = () => {
  const { id } = useParams();
  const esNuevo = !id || id === 'nuevo';
  const navegar = useNavigate();
  const confirmar = useConfirmacion();
  const { usuario: actual, autenticacion } = useSesion();
  const conMicrosoft = autenticacion === 'entra';
  const { usuario, listaRol, error: errorCarga, recargar } = useUsuario(esNuevo ? '' : id);
  const [dato, setDato] = useState(esNuevo ? { ...USUARIO_VACIO } : null);
  const [rolPendiente, setRolPendiente] = useState([]);
  const [error, setError] = useState('');
  const [errorRol, setErrorRol] = useState('');
  const [guardando, setGuardando] = useState(false);
  const volver = () => navegar(LISTADO_USUARIO);

  // Los datos se toman una sola vez, al abrir: recargar los roles no pisa lo que la persona está escribiendo.
  useEffect(() => {
    if (usuario && dato === null) {
      setDato({ ...USUARIO_VACIO, usuario: usuario.usuario, nombre: usuario.nombre, activo: usuario.activo });
    }
  }, [usuario, dato]);

  const etiqueta = esNuevo ? 'Crear usuario' : 'Editar usuario';
  const asignado = esNuevo ? rolPendiente : (usuario?.roles ?? []).map((rol) => rol.id);

  const alternarRol = async (rol, asignar) => {
    const siguiente = asignar ? [...asignado, rol.id] : asignado.filter((otro) => otro !== rol.id);
    if (esNuevo) {
      setRolPendiente(siguiente);
      return;
    }
    if (!asignar) {
      const aceptado = await confirmar({
        titulo: 'Quitar rol',
        mensaje: `${usuario.nombre} dejará de tener el rol «${rol.nombre}» y sus acciones. El cambio aplica de inmediato.`,
        textoConfirmar: 'Quitar',
        textoCancelar: 'Conservar',
        peligro: true,
      });
      if (!aceptado) return;
    }
    try {
      await mantenimientoApi.actualizarUsuario(usuario.id, { roles: siguiente });
      setErrorRol('');
      await recargar();
    } catch (causa) {
      console.warn('No se pudo cambiar el rol del usuario', causa?.message);
      setErrorRol(causa?.message || 'No se pudo cambiar el rol.');
    }
  };

  const guardar = async (evento) => {
    evento.preventDefault();
    if (!dato.nombre.trim() || (esNuevo && !dato.usuario.trim())) {
      setError('Escriba el nombre y el usuario.');
      return;
    }
    if ((esNuevo || dato.clave) && dato.clave.length < 8) {
      setError('La contraseña debe tener al menos 8 caracteres.');
      return;
    }
    setGuardando(true);
    setError('');
    const nombre = dato.nombre.trim();
    try {
      if (esNuevo) {
        await mantenimientoApi.crearUsuario({ usuario: dato.usuario.trim(), nombre, clave: dato.clave, roles: rolPendiente });
      } else {
        await mantenimientoApi.actualizarUsuario(usuario.id, {
          nombre, activo: dato.activo, ...(dato.clave ? { clave: dato.clave } : {}),
        });
      }
      navegar(LISTADO_USUARIO, { state: { aviso: esNuevo ? `Usuario «${nombre}» creado.` : `Cambios de «${nombre}» guardados.` } });
    } catch (causa) {
      console.warn('No se pudo guardar el usuario', causa?.message);
      setError(causa?.message || 'No se pudo guardar el usuario.');
      setGuardando(false);
    }
  };

  const listo = Boolean(dato);
  return (
    <PaginaDetalleComponent
      className="mantenimiento"
      etiqueta={etiqueta}
      titulo={esNuevo ? 'Nuevo usuario' : (usuario?.nombre ?? 'Usuario')}
      onVolver={volver}
      listo={listo}
      errorCarga={errorCarga}
      textoCargando="Cargando el usuario"
      etiquetaSecciones="Secciones del usuario"
      secciones={listo ? [
        {
          id: 'datos', titulo: 'Datos generales',
          contenido: (
            // Formulario solo de esta sección: la tabla de roles tiene sus propios filtros.
            <form id={FORMULARIO} onSubmit={guardar} noValidate aria-label="Datos generales del usuario">
              <FormularioUsuarioComponent dato={dato} onCambiar={setDato} esNuevo={esNuevo} conMicrosoft={conMicrosoft}
                puedeDesactivar={usuario?.id !== actual?.id} />
            </form>
          ),
        },
        {
          id: 'roles', titulo: 'Roles', contador: asignado.length,
          contenido: (
            <>
              <p className="form-hint">
                {esNuevo ? 'Los roles marcados se asignan al guardar.' : 'Marcar o desmarcar un rol aplica de inmediato.'}
              </p>
              <TablaRolUsuarioComponent listaRol={listaRol} asignado={asignado} onAlternar={alternarRol} error={errorRol} />
            </>
          ),
        },
      ] : []}
      pie={{ formulario: FORMULARIO, volverA: LISTADO_USUARIO, guardando, error }}
    />
  );
};

export default EditarUsuarioComponent;
