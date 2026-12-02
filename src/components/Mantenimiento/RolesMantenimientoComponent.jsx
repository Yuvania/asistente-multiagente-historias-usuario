import React, { useMemo, useState } from 'react';
import { ListChecks, Pencil, PlusCircle, ToggleLeft, ToggleRight, Trash2 } from 'lucide-react';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { SelectorComponent } from '../Comun/SelectorComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { BotonIconoComponent } from '../Comun/BotonIconoComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { FiltroBusquedaComponent } from '../Comun/FiltroBusquedaComponent';
import { TablaPaginadaComponent } from '../Comun/TablaPaginadaComponent';
import { usePaginacionLocal } from '../../hooks/usePaginacionLocal';
import { mantenimientoApi } from '../../services/seguridadApi';
import { useSesion } from '../Sesion/SesionContext';
import { useConfirmacion } from '../Comun/ConfirmacionComponent';
import { ACCION } from '../../config/acciones';
import { normalizarTexto } from '../../utils/paginacionHistoria';
import { DialogoRolComponent } from './DialogoRolComponent';
import { DialogoAccionesRolComponent } from './DialogoAccionesRolComponent';

const ROL_ADMINISTRADOR = 'Administrador';
const FILTRO_VACIO = Object.freeze({ nombre: '', estado: '' });
const OPCION_ESTADO = [
  { value: '', label: 'Todos' }, { value: 'activo', label: 'Activo' }, { value: 'inactivo', label: 'Inactivo' },
];

// Roles y acciones (como en KADSI): filtros, tabla paginada y, por fila, Editar (nombre), Acciones del rol,
// Activar o Inactivar y Eliminar. Crear y Editar piden solo el nombre; las acciones se asignan en su propia ventana.
export const RolesMantenimientoComponent = ({ listaRol, listaAccion, alCambiar }) => {
  const { puede } = useSesion();
  const confirmar = useConfirmacion();
  const editable = puede(ACCION.ROL_ADMINISTRAR);
  const [borrador, setBorrador] = useState(FILTRO_VACIO);
  const [filtro, setFiltro] = useState(FILTRO_VACIO);
  const [dialogoNombre, setDialogoNombre] = useState(null); // { rol } para editar o { rol: null } para crear
  const [rolAcciones, setRolAcciones] = useState(null);
  const [aviso, setAviso] = useState('');
  const [error, setError] = useState('');

  const filtrada = useMemo(() => listaRol.filter((rol) => {
    if (filtro.nombre && !normalizarTexto(rol.nombre).includes(normalizarTexto(filtro.nombre))) return false;
    if (filtro.estado === 'activo') return rol.activo !== false;
    if (filtro.estado === 'inactivo') return rol.activo === false;
    return true;
  }), [listaRol, filtro]);
  const pagina = usePaginacionLocal(filtrada);

  const avisar = (texto) => {
    setError('');
    setAviso(texto);
  };
  const fallar = (fallo, texto) => {
    console.error(texto, fallo);
    setAviso('');
    setError(fallo?.message || texto);
  };

  const cambiarEstado = async (rol) => {
    const activar = rol.activo === false;
    const aceptado = await confirmar({
      titulo: activar ? 'Activar rol' : 'Inactivar rol',
      mensaje: activar
        ? `Las personas con el rol «${rol.nombre}» volverán a tener sus acciones.`
        : `Las personas con el rol «${rol.nombre}» dejarán de tener sus acciones. El rol conserva sus acciones y sus usuarios.`,
      textoConfirmar: activar ? 'Activar' : 'Inactivar',
      textoCancelar: 'Cancelar',
      peligro: !activar,
    });
    if (!aceptado) return;
    try {
      await mantenimientoApi.actualizarRol(rol.id, { activo: activar });
      avisar(`Rol «${rol.nombre}» ${activar ? 'activado' : 'inactivado'}.`);
      await alCambiar();
    } catch (fallo) {
      fallar(fallo, 'No se pudo cambiar el estado del rol.');
    }
  };

  const eliminar = async (rol) => {
    const aceptado = await confirmar({
      titulo: 'Eliminar rol',
      mensaje: `Se eliminará el rol «${rol.nombre}»${rol.usuarios ? ` y se quitará a ${rol.usuarios} usuario(s)` : ''}.`,
      textoConfirmar: 'Eliminar',
      textoCancelar: 'Conservar',
      peligro: true,
    });
    if (!aceptado) return;
    try {
      await mantenimientoApi.eliminarRol(rol.id);
      avisar(`Rol «${rol.nombre}» eliminado.`);
      await alCambiar();
    } catch (fallo) {
      fallar(fallo, 'No se pudo eliminar el rol.');
    }
  };

  const columnas = [
    {
      titulo: 'Acciones',
      className: 'tabla-paginada__acciones',
      render: (rol) => {
        const esAdministrador = rol.nombre === ROL_ADMINISTRADOR;
        const activo = rol.activo !== false;
        return (
          <div className="acciones-historia">
            {editable && <BotonIconoComponent icon={Pencil} etiqueta={`Editar rol ${rol.nombre}`} onClick={() => setDialogoNombre({ rol })} />}
            <BotonIconoComponent icon={ListChecks} etiqueta={`Acciones del rol ${rol.nombre}`} onClick={() => setRolAcciones(rol)} />
            {editable && !esAdministrador && (
              <BotonIconoComponent
                icon={activo ? ToggleRight : ToggleLeft}
                etiqueta={`${activo ? 'Inactivar' : 'Activar'} rol ${rol.nombre}`}
                onClick={() => cambiarEstado(rol)}
              />
            )}
            {editable && !esAdministrador && (
              <BotonIconoComponent icon={Trash2} variant="danger" etiqueta={`Eliminar rol ${rol.nombre}`} onClick={() => eliminar(rol)} />
            )}
          </div>
        );
      },
    },
    { titulo: 'Nombre del rol', clave: 'nombre' },
    {
      titulo: 'Estado',
      render: (rol) => (rol.activo === false
        ? <InsigniaComponent variant="borrador">Inactivo</InsigniaComponent>
        : <InsigniaComponent variant="aprobada">Activo</InsigniaComponent>),
    },
  ];

  return (
    <div className="mantenimiento">
      {editable && (
        <div className="mantenimiento__crear">
          <BotonComponent variant="primary" icon={PlusCircle} onClick={() => setDialogoNombre({ rol: null })}>Crear</BotonComponent>
        </div>
      )}
      {aviso && <AlertaComponent type="success" title="Listo">{aviso}</AlertaComponent>}
      {error && <AlertaComponent type="danger" title="No se pudo completar">{error}</AlertaComponent>}

      <FiltroBusquedaComponent
        etiqueta="Filtros de roles"
        onBuscar={() => setFiltro({ ...borrador })}
        onLimpiar={() => { setBorrador(FILTRO_VACIO); setFiltro(FILTRO_VACIO); }}
      >
        <CampoTextoComponent label="Nombre del rol" id="filtro-rol-nombre" value={borrador.nombre} maxLength={80}
          placeholder="Parte del nombre" onChange={(evento) => setBorrador({ ...borrador, nombre: evento.target.value })} />
        <SelectorComponent label="Estado" id="filtro-rol-estado" value={borrador.estado} options={OPCION_ESTADO}
          onChange={(evento) => setBorrador({ ...borrador, estado: evento.target.value })} />
      </FiltroBusquedaComponent>

      <TablaPaginadaComponent
        etiqueta="Roles"
        columnas={columnas}
        registros={pagina.registros}
        paginaInfo={pagina.paginaInfo}
        onCambiarPagina={pagina.cambiarPagina}
        onCambiarCantidad={pagina.cambiarCantidad}
        mensajeVacio="No hay roles que coincidan con los filtros."
      />

      {dialogoNombre && (
        <DialogoRolComponent
          rol={dialogoNombre.rol}
          onCerrar={() => setDialogoNombre(null)}
          onGuardado={async (guardado, creado) => {
            setDialogoNombre(null);
            avisar(creado
              ? `Rol «${guardado.nombre}» creado. Asígnele acciones con el ícono «Acciones del rol».`
              : `Rol «${guardado.nombre}» actualizado.`);
            await alCambiar();
          }}
        />
      )}
      {rolAcciones && (
        <DialogoAccionesRolComponent
          rol={rolAcciones}
          listaAccion={listaAccion}
          editable={editable}
          onCerrar={() => setRolAcciones(null)}
          onGuardado={async (guardado) => {
            setRolAcciones(null);
            avisar(`Acciones de «${guardado.nombre}» guardadas. Aplican de inmediato a los usuarios con este rol.`);
            await alCambiar();
          }}
        />
      )}
    </div>
  );
};
