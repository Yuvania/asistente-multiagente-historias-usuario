import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { PlusCircle } from 'lucide-react';
import { TituloPaginaComponent } from '../Comun/TituloPaginaComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { SelectorComponent } from '../Comun/SelectorComponent';
import { FiltroBusquedaComponent } from '../Comun/FiltroBusquedaComponent';
import { TablaPaginadaComponent, CANTIDAD_POR_PAGINA } from '../Comun/TablaPaginadaComponent';
import { InsigniaComponent, InsigniaEstadoComponent } from '../Comun/InsigniaEstadoComponent';
import { DialogoEliminarHistoriaComponent } from './DialogoEliminarHistoriaComponent';
import { AccionesHistoriaComponent } from './AccionesHistoriaComponent';
import { HuEnProcesoComponent } from './HuEnProcesoComponent';
import { useEliminarHistoria } from '../../hooks/useEliminarHistoria';
import { useSistemaActivo } from '../../hooks/useSistemaActivo';
import { usePaginacionLocal } from '../../hooks/usePaginacionLocal';
import { EVENTO_SINCRONIZADO, esperarEscrituras, getStoredStories, sincronizacionActiva } from '../../utils/storage';
import { historiasApi, repositorioErrorMessage } from '../../services/repositorioApi';
import { etiquetaHistoria } from '../../utils/plantillaHu';
import { estadoVisible, tieneAdenda } from '../../utils/documentosHu';
import {
  FILTRO_HISTORIA_VACIO, OPCION_ESTADO_HISTORIA, fechaCorta, filtrarHistoria, listaAnio,
} from '../../utils/paginacionHistoria';
import { useSesion } from '../Sesion/SesionContext';
import { ACCION } from '../../config/acciones';

// Listado de historias: filtros (Código, Título, Estado, Sistema y Año) con Limpiar y Buscar, y una tabla paginada.
// En la aplicación real la página la arma el servidor (no se descargan todas las historias); sin backend
// (pruebas, desarrollo local) se pagina la caché del navegador con los mismos filtros.
export const ListaHistoriaUsuarioComponent = () => {
  const navigate = useNavigate();
  const { puede } = useSesion();
  const { listaNombre: listaSistema } = useSistemaActivo();
  const enServidor = sincronizacionActiva();

  const [borrador, setBorrador] = useState(FILTRO_HISTORIA_VACIO);
  const [filtro, setFiltro] = useState(FILTRO_HISTORIA_VACIO);
  const [pagina, setPagina] = useState(1);
  const [cantidad, setCantidad] = useState(CANTIDAD_POR_PAGINA[0]);
  const [respuesta, setRespuesta] = useState({ registros: [], paginaInfo: null, listaAnio: [] });
  const [cargando, setCargando] = useState(enServidor);
  const [error, setError] = useState('');
  const [recarga, setRecarga] = useState(0);

  // Sin backend: la caché local, filtrada y paginada en el navegador.
  const [listaLocal, setListaLocal] = useState(() => (enServidor ? [] : getStoredStories()));
  useEffect(() => {
    if (enServidor) return undefined;
    const refrescar = () => setListaLocal(getStoredStories());
    window.addEventListener(EVENTO_SINCRONIZADO, refrescar);
    return () => window.removeEventListener(EVENTO_SINCRONIZADO, refrescar);
  }, [enServidor]);
  const filtradaLocal = useMemo(() => filtrarHistoria(listaLocal, filtro), [listaLocal, filtro]);
  const local = usePaginacionLocal(filtradaLocal, cantidad);

  useEffect(() => {
    if (!enServidor) return undefined;
    const control = new AbortController();
    setCargando(true);
    setError('');
    historiasApi.pagina({ ...filtro, pagina, cantidad }, { signal: control.signal })
      .then((datos) => setRespuesta({
        registros: datos?.registros ?? [], paginaInfo: datos?.paginaInfo ?? null, listaAnio: datos?.listaAnio ?? [],
      }))
      .catch((fallo) => {
        // Una petición cancelada (cambió el filtro o la página) no es un error para la persona.
        if (control.signal.aborted || fallo?.name === 'AbortError') return;
        console.warn('No se pudo cargar el listado de historias', fallo?.message);
        setError(repositorioErrorMessage(fallo));
      })
      .finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, [enServidor, filtro, pagina, cantidad, recarga]);

  // Si otra pestaña o dispositivo cambió las historias, se vuelve a pedir la página actual.
  useEffect(() => {
    if (!enServidor) return undefined;
    const refrescar = () => setRecarga((valor) => valor + 1);
    window.addEventListener(EVENTO_SINCRONIZADO, refrescar);
    return () => window.removeEventListener(EVENTO_SINCRONIZADO, refrescar);
  }, [enServidor]);

  const eliminar = useEliminarHistoria(() => {
    // En el servidor, la página se vuelve a pedir cuando el borrado ya llegó a la base de datos.
    if (enServidor) esperarEscrituras().then(() => setRecarga((valor) => valor + 1));
    else setListaLocal(getStoredStories());
  });

  const cambiarCampo = (campo) => (evento) => setBorrador((previo) => ({ ...previo, [campo]: evento.target.value }));
  const buscar = useCallback(() => {
    setFiltro({ ...borrador });
    setPagina(1);
    local.cambiarPagina(1);
  }, [borrador, local]);
  const limpiar = () => {
    setBorrador(FILTRO_HISTORIA_VACIO);
    setFiltro(FILTRO_HISTORIA_VACIO);
    setPagina(1);
  };
  const cambiarCantidad = (nueva) => {
    setCantidad(nueva);
    setPagina(1);
    local.cambiarCantidad(nueva);
  };

  const registros = enServidor ? respuesta.registros : local.registros;
  const paginaInfo = enServidor ? respuesta.paginaInfo : local.paginaInfo;
  const opcionAnio = enServidor ? respuesta.listaAnio : listaAnio(listaLocal);
  const hayFiltro = Object.values(filtro).some(Boolean);

  const columnas = [
    {
      titulo: 'Acciones',
      className: 'tabla-paginada__acciones',
      render: (story) => (
        <AccionesHistoriaComponent
          story={story}
          onVer={() => navigate(`/historias/${story.id}`)}
          onEditar={() => navigate(`/historias/${story.id}/editar`)}
          onSolicitarCambio={() => navigate(`/historias/${story.id}/solicitar-cambio`)}
          onEliminar={eliminar.requestDelete}
        />
      ),
    },
    {
      titulo: 'Número de HU',
      className: 'tabla-paginada__codigo',
      render: (story) => etiquetaHistoria(story),
    },
    { titulo: 'Título', clave: 'title', className: 'tabla-paginada__texto' },
    {
      titulo: 'Estado',
      render: (story) => (
        <span className="tabla-paginada__estado">
          <InsigniaEstadoComponent status={estadoVisible(story)} />
          {tieneAdenda(story) && <InsigniaComponent variant="adenda">Con adenda</InsigniaComponent>}
        </span>
      ),
    },
    { titulo: 'Sistema', render: (story) => story.system || '—' },
    { titulo: 'Fecha de creación', className: 'tabla-paginada__fecha', render: (story) => fechaCorta(story.createdAt) },
  ];

  return (
    <div>
      <TituloPaginaComponent
        title="Historias de Usuario"
        description="Consulte, filtre y abra las historias registradas."
        action={puede(ACCION.HISTORIA_CREAR) && (
          <BotonComponent variant="primary" icon={PlusCircle} onClick={() => navigate('/historias/nueva')}>
            Crear
          </BotonComponent>
        )}
      />

      <HuEnProcesoComponent />

      <FiltroBusquedaComponent etiqueta="Filtros de historias" onBuscar={buscar} onLimpiar={limpiar}>
        <CampoTextoComponent label="Código" id="filtro-codigo" value={borrador.codigo} onChange={cambiarCampo('codigo')}
          placeholder="HU-MAT-EST-001" maxLength={60} />
        <CampoTextoComponent label="Título" id="filtro-titulo" value={borrador.titulo} onChange={cambiarCampo('titulo')}
          placeholder="Parte del título" maxLength={200} />
        <SelectorComponent label="Estado" id="filtro-estado" value={borrador.estado} onChange={cambiarCampo('estado')}
          options={OPCION_ESTADO_HISTORIA} />
        <SelectorComponent label="Sistema" id="filtro-sistema" value={borrador.sistema} onChange={cambiarCampo('sistema')}
          options={[{ value: '', label: 'Todos' }, ...listaSistema.map((nombre) => ({ value: nombre, label: nombre }))]} />
        <SelectorComponent label="Año" id="filtro-anio" value={borrador.anio} onChange={cambiarCampo('anio')}
          options={[{ value: '', label: 'Todos' }, ...opcionAnio.map((anio) => ({ value: String(anio), label: String(anio) }))]} />
      </FiltroBusquedaComponent>

      {error && <AlertaComponent type="danger" title="No se pudo cargar el listado">{error}</AlertaComponent>}

      <TablaPaginadaComponent
        etiqueta="Historias de usuario"
        columnas={columnas}
        registros={registros}
        paginaInfo={paginaInfo ?? undefined}
        cargando={cargando}
        onCambiarPagina={enServidor ? setPagina : local.cambiarPagina}
        onCambiarCantidad={cambiarCantidad}
        mensajeVacio={hayFiltro ? 'No hay historias que coincidan con los filtros.' : 'Aún no se ha creado ninguna historia de usuario.'}
      />

      {eliminar.storyToDelete && (
        <DialogoEliminarHistoriaComponent
          story={eliminar.storyToDelete}
          isDeleting={eliminar.isDeleting}
          error={eliminar.deleteError}
          onCancel={eliminar.cancelDelete}
          onConfirm={eliminar.confirmDelete}
        />
      )}
    </div>
  );
};
