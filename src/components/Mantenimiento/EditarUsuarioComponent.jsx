import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { TituloPaginaComponent } from '../Comun/TituloPaginaComponent';
import { TarjetaComponent } from '../Comun/TarjetaComponent';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { CargandoComponent } from '../Comun/CargandoComponent';
import { mantenimientoApi } from '../../services/seguridadApi';
import { useSesion } from '../Sesion/SesionContext';

const LISTADO = '/seguridad/usuarios';
const NUEVO = Object.freeze({ id: '', usuario: '', nombre: '', clave: '', activo: true, roles: [] });

// Crear o editar un usuario en su propia pantalla (Seguridad › Usuarios › Editar): solo se ve lo que se está
// editando. Al guardar o cancelar se vuelve al listado; «Atrás» del navegador también.
export const EditarUsuarioComponent = () => {
  const { id } = useParams();
  const esNuevo = !id || id === 'nuevo';
  const navegar = useNavigate();
  const { usuario: actual, autenticacion } = useSesion();
  // Con Microsoft la contraseña y la verificación en dos pasos las administra Microsoft: aquí solo roles y estado.
  const conMicrosoft = autenticacion === 'entra';
  const [listaRol, setListaRol] = useState([]);
  const [edicion, setEdicion] = useState(esNuevo ? { ...NUEVO } : null);
  const [error, setError] = useState('');
  const [guardando, setGuardando] = useState(false);

  useEffect(() => {
    let vigente = true;
    const cargar = async () => {
      try {
        const [roles, encontrado] = await Promise.all([
          mantenimientoApi.listarRol(),
          esNuevo ? Promise.resolve(null) : mantenimientoApi.obtenerUsuario(id),
        ]);
        if (!vigente) return;
        setListaRol(roles);
        if (encontrado) setEdicion({ ...encontrado, clave: '', roles: encontrado.roles.map((rol) => rol.id) });
      } catch (fallo) {
        console.error('No se pudo cargar el usuario:', fallo);
        if (vigente) setError(fallo?.message || 'No se pudo cargar el usuario.');
      }
    };
    cargar();
    return () => { vigente = false; };
  }, [id, esNuevo]);

  const cambiar = (campo) => (evento) => setEdicion((anterior) => ({ ...anterior, [campo]: evento.target.value }));
  const alternarRol = (rolId) => setEdicion((anterior) => ({
    ...anterior,
    roles: anterior.roles.includes(rolId) ? anterior.roles.filter((otro) => otro !== rolId) : [...anterior.roles, rolId],
  }));

  const guardar = async (evento) => {
    evento.preventDefault();
    if (!edicion.nombre.trim() || (esNuevo && !edicion.usuario.trim())) {
      setError('Escriba el nombre y el usuario.');
      return;
    }
    if ((esNuevo || edicion.clave) && edicion.clave.length < 8) {
      setError('La contraseña debe tener al menos 8 caracteres.');
      return;
    }
    setGuardando(true);
    setError('');
    try {
      if (esNuevo) {
        await mantenimientoApi.crearUsuario({
          usuario: edicion.usuario.trim(), nombre: edicion.nombre.trim(), clave: edicion.clave, roles: edicion.roles,
        });
      } else {
        await mantenimientoApi.actualizarUsuario(edicion.id, {
          nombre: edicion.nombre.trim(), activo: edicion.activo, roles: edicion.roles,
          ...(edicion.clave ? { clave: edicion.clave } : {}),
        });
      }
      const nombre = edicion.nombre.trim();
      navegar(LISTADO, { state: { aviso: esNuevo ? `Usuario «${nombre}» creado.` : `Cambios de «${nombre}» guardados.` } });
    } catch (fallo) {
      console.error('No se pudo guardar el usuario:', fallo);
      setError(fallo?.message || 'No se pudo guardar el usuario.');
      setGuardando(false);
    }
  };

  const titulo = esNuevo ? 'Crear usuario' : 'Editar usuario';
  if (!edicion) {
    return (
      <div>
        <TituloPaginaComponent title={titulo} />
        {error
          ? <AlertaComponent type="danger" title="No se pudo cargar">{error}</AlertaComponent>
          : <CargandoComponent texto="Cargando el usuario" />}
        <div className="mantenimiento__botones">
          <Link className="btn btn--outline btn--md" to={LISTADO}>Volver</Link>
        </div>
      </div>
    );
  }

  return (
    <div>
      <TituloPaginaComponent
        title={titulo}
        description={esNuevo ? 'Indique sus datos y los roles que tendrá.' : `Asigne o quite roles a ${edicion.nombre}. El cambio aplica de inmediato.`}
      />
      <form className="mantenimiento" onSubmit={guardar} aria-label={titulo} noValidate>
        <TarjetaComponent title="Datos generales">
          <div className="mantenimiento__campos">
            <CampoTextoComponent label="Nombre" id="usuario-nombre" required maxLength={120}
              value={edicion.nombre} onChange={cambiar('nombre')} />
            <CampoTextoComponent label="Usuario" id="usuario-usuario" required={esNuevo} disabled={!esNuevo}
              maxLength={60} autoComplete="off" value={edicion.usuario} onChange={cambiar('usuario')}
              hint={esNuevo ? 'Letras, números, punto o guion. Ej. ana.mora' : 'El usuario no se cambia.'} />
            {!conMicrosoft && (
              <CampoTextoComponent label={esNuevo ? 'Contraseña' : 'Nueva contraseña'} id="usuario-clave" type="password"
                required={esNuevo} autoComplete="new-password" maxLength={200} value={edicion.clave} onChange={cambiar('clave')}
                hint={esNuevo ? 'Al menos 8 caracteres.' : 'Déjela en blanco para no cambiarla.'} />
            )}
          </div>
          {!esNuevo && edicion.id !== actual?.id && (
            <label className="mantenimiento__casilla">
              <input type="checkbox" checked={edicion.activo}
                onChange={(evento) => setEdicion((anterior) => ({ ...anterior, activo: evento.target.checked }))} />
              <span>Usuario activo (si se desactiva, no puede ingresar)</span>
            </label>
          )}
        </TarjetaComponent>

        <TarjetaComponent title="Roles">
          <fieldset className="mantenimiento__grupo">
            <legend className="sr-only">Roles de {edicion.nombre || 'la persona'}</legend>
            {listaRol.map((rol) => (
              <label key={rol.id} className="mantenimiento__casilla">
                <input type="checkbox" checked={edicion.roles.includes(rol.id)} onChange={() => alternarRol(rol.id)} />
                <span>{rol.nombre}{rol.activo === false ? ' (inactivo)' : ''}</span>
                {rol.descripcion && <span className="form-hint">{rol.descripcion}</span>}
              </label>
            ))}
          </fieldset>
        </TarjetaComponent>

        {error && <AlertaComponent type="danger" title="No se pudo guardar">{error}</AlertaComponent>}
        <div className="mantenimiento__botones">
          <Link className="btn btn--outline btn--md" to={LISTADO}>Cancelar</Link>
          <BotonComponent type="submit" variant="primary" disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar'}</BotonComponent>
        </div>
      </form>
    </div>
  );
};

export default EditarUsuarioComponent;
