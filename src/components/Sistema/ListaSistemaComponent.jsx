import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Eye, Pencil, PlusCircle, Trash2 } from 'lucide-react';
import { TituloPaginaComponent } from '../Comun/TituloPaginaComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { BotonIconoComponent } from '../Comun/BotonIconoComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { FiltroBusquedaComponent } from '../Comun/FiltroBusquedaComponent';
import { TablaPaginadaComponent } from '../Comun/TablaPaginadaComponent';
import { usePaginacionLocal } from '../../hooks/usePaginacionLocal';
import { Permitido, useSesion } from '../Sesion/SesionContext';
import { useConfirmacion } from '../Comun/ConfirmacionComponent';
import { ACCION } from '../../config/acciones';
import { sistemasApi } from '../../services/sistemasApi';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { textoFuente } from '../../utils/formatoSistema';
import { fechaCorta, normalizarTexto } from '../../utils/paginacionHistoria';

const FILTRO_VACIO = Object.freeze({ nombre: '' });

// Mantenimiento › Sistemas: filtro y tabla paginada. Por fila: Ver (solo lectura), Editar (todo editable) y
// Eliminar, que solo se permite si el sistema no tiene historias de usuario (primero se eliminan sus HU).
export const ListaSistemaComponent = () => {
  const navegar = useNavigate();
  const ubicacion = useLocation();
  const { puede } = useSesion();
  const confirmar = useConfirmacion();
  const [listaSistema, setListaSistema] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');
  const [aviso, setAviso] = useState(ubicacion.state?.aviso ?? '');
  const [borrador, setBorrador] = useState(FILTRO_VACIO);
  const [filtro, setFiltro] = useState(FILTRO_VACIO);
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
    <div className="sistema">
      <TituloPaginaComponent
        title="Sistemas"
        description="Los sistemas que pueden recibir historias de usuario. Al crearlos quedan disponibles para las HU."
        action={(
          <Permitido accion={ACCION.SISTEMA_ADMINISTRAR}>
            <BotonComponent icon={PlusCircle} onClick={() => navegar('/mantenimiento/sistemas/nuevo')}>Crear</BotonComponent>
          </Permitido>
        )}
      />

      <FiltroBusquedaComponent
        etiqueta="Filtros de sistemas"
        onBuscar={() => setFiltro({ ...borrador })}
        onLimpiar={() => { setBorrador(FILTRO_VACIO); setFiltro(FILTRO_VACIO); }}
      >
        <CampoTextoComponent label="Nombre del sistema" id="filtro-sistema-nombre" value={borrador.nombre} maxLength={120}
          placeholder="Parte del nombre" onChange={(evento) => setBorrador({ ...borrador, nombre: evento.target.value })} />
      </FiltroBusquedaComponent>

      {aviso && <AlertaComponent type="success" title="Listo">{aviso}</AlertaComponent>}
      {error && <AlertaComponent type="danger" title="No se pudo completar">{error}</AlertaComponent>}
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
    </div>
  );
};
