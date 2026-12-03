import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { PaginaDetalleComponent } from '../Comun/PaginaDetalleComponent';
import { useConfirmacion } from '../Comun/ConfirmacionComponent';
import { useRol } from '../../hooks/useRol';
import { mantenimientoApi } from '../../services/seguridadApi';
import {
  FormularioRolComponent, LISTADO_ROL, ROL_ADMINISTRADOR, ROL_VACIO, TablaAccionRolComponent, auditoriaRol,
} from './DatosRolComponent';

const FORMULARIO = 'formulario-rol';

// Seguridad › Roles › Editar y Crear: las mismas secciones que Ver, editables.
// - Editar: «Guardar» guarda los datos generales; una acción se asigna o se quita de una vez al marcar su casilla
//   (quitarla pide confirmación) y aplica de inmediato a las personas con el rol.
// - Crear: todo, acciones incluidas, se guarda al presionar Guardar.
export const EditarRolComponent = () => {
  const { id } = useParams();
  const esNuevo = !id || id === 'nuevo';
  const navegar = useNavigate();
  const confirmar = useConfirmacion();
  const { rol, listaAccion, error: errorCarga, recargar } = useRol(esNuevo ? '' : id);
  const [dato, setDato] = useState(esNuevo ? { ...ROL_VACIO } : null);
  const [accionPendiente, setAccionPendiente] = useState([]);
  const [error, setError] = useState('');
  const [errorAccion, setErrorAccion] = useState('');
  const [guardando, setGuardando] = useState(false);
  const volver = () => navegar(LISTADO_ROL);

  // Los datos se toman una sola vez, al abrir: recargar las acciones no pisa lo que la persona está escribiendo.
  useEffect(() => {
    if (rol && dato === null) setDato({ nombre: rol.nombre, descripcion: rol.descripcion ?? '' });
  }, [rol, dato]);

  const etiqueta = esNuevo ? 'Crear rol' : 'Editar rol';
  const asignado = esNuevo ? accionPendiente : (rol?.acciones ?? []);

  const alternarAccion = async (accion, asignar) => {
    const siguiente = asignar ? [...asignado, accion.id] : asignado.filter((otra) => otra !== accion.id);
    if (esNuevo) {
      setAccionPendiente(siguiente);
      return;
    }
    if (!asignar) {
      const aceptado = await confirmar({
        titulo: 'Quitar acción',
        mensaje: `Las personas con el rol «${rol.nombre}» dejarán de poder «${accion.nombre}». El cambio aplica de inmediato.`,
        textoConfirmar: 'Quitar',
        textoCancelar: 'Conservar',
        peligro: true,
      });
      if (!aceptado) return;
    }
    try {
      await mantenimientoApi.actualizarRol(rol.id, { acciones: siguiente });
      setErrorAccion('');
      await recargar();
    } catch (causa) {
      console.warn('No se pudo cambiar la acción del rol', causa?.message);
      setErrorAccion(causa?.message || 'No se pudo cambiar la acción.');
    }
  };

  const guardar = async (evento) => {
    evento.preventDefault();
    const nombre = dato.nombre.trim();
    if (!nombre) {
      setError('Escriba el nombre del rol.');
      return;
    }
    setGuardando(true);
    setError('');
    try {
      if (esNuevo) {
        await mantenimientoApi.crearRol({ nombre, descripcion: dato.descripcion.trim(), acciones: accionPendiente });
      } else {
        await mantenimientoApi.actualizarRol(rol.id, { nombre, descripcion: dato.descripcion.trim() });
      }
      navegar(LISTADO_ROL, { state: { aviso: esNuevo ? `Rol «${nombre}» creado.` : `Cambios de «${nombre}» guardados.` } });
    } catch (causa) {
      console.warn('No se pudo guardar el rol', causa?.message);
      setError(causa?.message || 'No se pudo guardar el rol.');
      setGuardando(false);
    }
  };

  const listo = Boolean(dato);
  return (
    <PaginaDetalleComponent
      className="mantenimiento"
      etiqueta={etiqueta}
      titulo={esNuevo ? 'Nuevo rol' : (rol?.nombre ?? 'Rol')}
      auditoria={esNuevo || !rol ? [] : auditoriaRol(rol)}
      onVolver={volver}
      listo={listo}
      errorCarga={errorCarga}
      textoCargando="Cargando el rol"
      etiquetaSecciones="Secciones del rol"
      secciones={listo ? [
        {
          id: 'datos', titulo: 'Datos generales',
          contenido: (
            // Formulario solo de esta sección: la tabla de acciones tiene sus propios filtros.
            <form id={FORMULARIO} onSubmit={guardar} noValidate aria-label="Datos generales del rol">
              <FormularioRolComponent dato={dato} onCambiar={setDato} nombreBloqueado={rol?.nombre === ROL_ADMINISTRADOR} />
            </form>
          ),
        },
        {
          id: 'acciones', titulo: 'Acciones', contador: asignado.length,
          contenido: (
            <>
              <p className="form-hint">
                {esNuevo ? 'Las acciones marcadas se asignan al guardar.'
                  : 'Marcar o desmarcar una acción aplica de inmediato a las personas con este rol.'}
              </p>
              <TablaAccionRolComponent listaAccion={listaAccion} asignado={asignado} onAlternar={alternarAccion} error={errorAccion} />
            </>
          ),
        },
      ] : []}
      pie={{ formulario: FORMULARIO, volverA: LISTADO_ROL, guardando, error }}
    />
  );
};
