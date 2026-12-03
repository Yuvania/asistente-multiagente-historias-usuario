import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, Pencil, Trash2 } from 'lucide-react';
import { BotonIconoComponent } from '../Comun/BotonIconoComponent';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { PaginaListadoComponent } from '../Comun/PaginaListadoComponent';
import { TablaPaginadaComponent } from '../Comun/TablaPaginadaComponent';
import { useConfirmacion } from '../Comun/ConfirmacionComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { useAviso } from '../../hooks/useAviso';
import { useFiltro } from '../../hooks/useFiltro';
import { usePaginacionLocal } from '../../hooks/usePaginacionLocal';
import { useSesion } from '../Sesion/SesionContext';
import { ACCION } from '../../config/acciones';
import { sistemasApi } from '../../services/sistemasApi';
import { textoFuente } from '../../utils/formatoSistema';
import { fechaCorta, normalizarTexto } from '../../utils/paginacionHistoria';

const FILTRO_VACIO = Object.freeze({ nombre: '' });

// Mantenimiento › Sistemas: filtro y tabla paginada. Por fila: Ver (solo lectura), Editar (todo editable) y
// Eliminar, que solo se permite si el sistema no tiene historias de usuario (primero se eliminan sus HU).
export const ListaSistemaComponent = () => {
  const navegar = useNavigate();
  const { puede } = useSesion();
  const confirmar = useConfirmacion();
  const [listaSistema, setListaSistema] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');
  const [aviso, setAviso] = useAviso();
  const filtroSistema = useFiltro(FILTRO_VACIO);
  const { borrador, filtro, cambiar } = filtroSistema;
  const puedeEditar = puede([ACCION.SISTEMA_ADMINISTRAR, ACCION.SISTEMA_FUENTE_APROBAR]);
  const puedeEliminar = puede(ACCION.SISTEMA_ADMINISTRAR);

  const cargar = useCallback((signal) => sistemasApi.listar({ signal })
    .then((respuesta) => setListaSistema(respuesta?.sistemas ?? []))
    .catch((causa) => {
      if (causa?.name === 'AbortError') return;
      console.warn('No se pudieron cargar los sistemas', causa?.message);
      setError(causa?.message || 'No se pudieron cargar los sistemas.');
    })
    .finally(() => { if (!signal?.aborted) setCargando(false); }), []);

  useEffect(() => {
    const control = new AbortController();
    cargar(control.signal);
    return () => control.abort();
  }, [cargar]);

  const eliminar = async (sistema) => {
    const aceptado = await confirmar({
      titulo: 'Eliminar sistema',
      mensaje: `Se eliminará «${sistema.nombre}» con su glosario y sus reglas. Solo se puede si no tiene historias de usuario.`,
      textoConfirmar: 'Eliminar',
      textoCancelar: 'Conservar',
      peligro: true,
    });
    if (!aceptado) return;
    try {
      await sistemasApi.eliminar(sistema.id);
      setError('');
      setAviso(`Sistema «${sistema.nombre}» eliminado.`);
      await cargar();
    } catch (causa) {
      console.warn('No se pudo eliminar el sistema', causa?.message);
      setAviso('');
      setError(causa?.message || 'No se pudo eliminar el sistema.');
    }
  };

  const filtrada = useMemo(() => listaSistema.filter((item) => {
    if (filtro.nombre && !normalizarTexto(item.nombre).includes(normalizarTexto(filtro.nombre))) return false;
    return true;
  }), [listaSistema, filtro]);
  const pagina = usePaginacionLocal(filtrada);

  const columnas = [
    {
      titulo: 'Acciones',
      className: 'tabla-paginada__acciones',
      render: (item) => (
        <div className="acciones-historia">
          <BotonIconoComponent icon={Eye} etiqueta={`Ver ${item.nombre}`} onClick={() => navegar(`/mantenimiento/sistemas/${item.id}`)} />
          {puedeEditar && (
            <BotonIconoComponent icon={Pencil} etiqueta={`Editar ${item.nombre}`}
              onClick={() => navegar(`/mantenimiento/sistemas/${item.id}/editar`)} />
          )}
          {puedeEliminar && (
            <BotonIconoComponent icon={Trash2} variant="danger" etiqueta={`Eliminar ${item.nombre}`} onClick={() => eliminar(item)} />
          )}
        </div>
      ),
    },
    { titulo: 'Sistema', clave: 'nombre' },
    {
      titulo: 'Fuentes',
      // Si no se pudo leer el código (por ejemplo, repositorio privado sin credencial), se ve aquí mismo.
      render: (item) => (item.aviso_codigo
        ? <InsigniaComponent variant="pendiente">Sin acceso al código</InsigniaComponent>
        : textoFuente(item.resumen)),
    },
    { titulo: 'Fecha de creación', className: 'tabla-paginada__fecha', render: (item) => fechaCorta(item.creado_en) },
  ];

  return (
    <PaginaListadoComponent
      className="sistema"
      titulo="Sistemas"
      descripcion="Los sistemas que pueden recibir historias de usuario. Al crearlos quedan disponibles para las HU."
      onCrear={puedeEliminar ? () => navegar('/mantenimiento/sistemas/nuevo') : null}
      aviso={aviso}
      error={error}
      etiquetaFiltro="Filtros de sistemas"
      filtro={filtroSistema}
      campos={(
        <CampoTextoComponent label="Nombre del sistema" id="filtro-sistema-nombre" value={borrador.nombre} maxLength={120}
          placeholder="Parte del nombre" onChange={cambiar('nombre')} />
      )}
    >
      <TablaPaginadaComponent
        etiqueta="Sistemas"
        columnas={columnas}
        registros={pagina.registros}
        paginaInfo={pagina.paginaInfo}
        cargando={cargando}
        onCambiarPagina={pagina.cambiarPagina}
        onCambiarCantidad={pagina.cambiarCantidad}
        mensajeVacio="No hay sistemas que coincidan con el filtro."
      />
    </PaginaListadoComponent>
  );
};
