import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, Pencil, ToggleLeft, ToggleRight, Trash2 } from 'lucide-react';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { SelectorComponent } from '../Comun/SelectorComponent';
import { BotonIconoComponent } from '../Comun/BotonIconoComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { PaginaListadoComponent } from '../Comun/PaginaListadoComponent';
import { TablaPaginadaComponent } from '../Comun/TablaPaginadaComponent';
import { useConfirmacion } from '../Comun/ConfirmacionComponent';
import { useAviso } from '../../hooks/useAviso';
import { useFiltro } from '../../hooks/useFiltro';
import { usePaginacionLocal } from '../../hooks/usePaginacionLocal';
import { mantenimientoApi } from '../../services/seguridadApi';
import { useSesion } from '../Sesion/SesionContext';
import { ACCION } from '../../config/acciones';
import { normalizarTexto } from '../../utils/paginacionHistoria';
import { LISTADO_ROL, ROL_ADMINISTRADOR } from './DatosRolComponent';

const FILTRO_VACIO = Object.freeze({ nombre: '', estado: '' });
const OPCION_ESTADO = [
  { value: '', label: 'Todos' }, { value: 'activo', label: 'Activo' }, { value: 'inactivo', label: 'Inactivo' },
];

// Roles y acciones: filtros, tabla paginada y, por fila, Ver (ojo), Editar (lápiz), Activar o Inactivar y Eliminar.
// Crear, Ver y Editar abren su propia pantalla, con los datos generales y las acciones del rol.
export const RolesMantenimientoComponent = ({ listaRol, alCambiar, errorCarga = '', reemplazo = null }) => {
  const { puede } = useSesion();
  const confirmar = useConfirmacion();
  const editable = puede(ACCION.ROL_ADMINISTRAR);
  const filtroRol = useFiltro(FILTRO_VACIO);
  const { borrador, filtro, cambiar } = filtroRol;
  const navegar = useNavigate();
  const [aviso, setAviso] = useAviso();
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
        const ruta = `${LISTADO_ROL}/${encodeURIComponent(rol.id)}`;
        return (
          <div className="acciones-historia">
            <BotonIconoComponent icon={Eye} etiqueta={`Ver rol ${rol.nombre}`} onClick={() => navegar(ruta)} />
            {editable && <BotonIconoComponent icon={Pencil} etiqueta={`Editar rol ${rol.nombre}`} onClick={() => navegar(`${ruta}/editar`)} />}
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
    <PaginaListadoComponent
      titulo="Roles y acciones"
      descripcion="Cree roles y asígneles acciones. Un rol inactivo deja de dar sus acciones."
      onCrear={editable ? () => navegar(`${LISTADO_ROL}/nuevo`) : null}
      reemplazo={reemplazo}
      aviso={aviso}
      error={errorCarga || error}
      etiquetaFiltro="Filtros de roles"
      filtro={filtroRol}
      campos={(
        <>
          <CampoTextoComponent label="Nombre del rol" id="filtro-rol-nombre" value={borrador.nombre} maxLength={80}
            placeholder="Parte del nombre" onChange={cambiar('nombre')} />
          <SelectorComponent label="Estado" id="filtro-rol-estado" value={borrador.estado} options={OPCION_ESTADO}
            onChange={cambiar('estado')} />
        </>
      )}
    >
      <TablaPaginadaComponent
        etiqueta="Roles"
        columnas={columnas}
        registros={pagina.registros}
        paginaInfo={pagina.paginaInfo}
        onCambiarPagina={pagina.cambiarPagina}
        onCambiarCantidad={pagina.cambiarCantidad}
        mensajeVacio="No hay roles que coincidan con los filtros."
      />
    </PaginaListadoComponent>
  );
};
