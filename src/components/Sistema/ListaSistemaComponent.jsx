import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, Eye, PlusCircle } from 'lucide-react';
import { TituloPaginaComponent } from '../Comun/TituloPaginaComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { BotonIconoComponent } from '../Comun/BotonIconoComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { SelectorComponent } from '../Comun/SelectorComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { FiltroBusquedaComponent } from '../Comun/FiltroBusquedaComponent';
import { TablaPaginadaComponent } from '../Comun/TablaPaginadaComponent';
import { usePaginacionLocal } from '../../hooks/usePaginacionLocal';
import { Permitido } from '../Sesion/SesionContext';
import { ACCION } from '../../config/acciones';
import { sistemasApi } from '../../services/sistemasApi';
import { estadoSistema } from '../../utils/formatoSistema';
import { fechaCorta, normalizarTexto } from '../../utils/paginacionHistoria';

const FILTRO_VACIO = Object.freeze({ nombre: '', estado: '' });
const OPCION_ESTADO = [
  { value: '', label: 'Todos' },
  { value: 'activos', label: 'Activos (aparecen al crear HU)' },
  { value: 'atencion', label: 'Requieren atención' },
];

const requiereAtencion = (item) => !item.aparece_en_hu || item.pendientes > 0 || item.cambios > 0;

// Mantenimiento › Sistemas: filtros y tabla paginada. El repositorio y las fuentes aprobadas se ven en el detalle.
export const ListaSistemaComponent = () => {
  const navegar = useNavigate();
  const [listaSistema, setListaSistema] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');
  const [borrador, setBorrador] = useState(FILTRO_VACIO);
  const [filtro, setFiltro] = useState(FILTRO_VACIO);

  useEffect(() => {
    const control = new AbortController();
    sistemasApi.listar({ signal: control.signal })
      .then((respuesta) => setListaSistema(respuesta?.sistemas ?? []))
      .catch((causa) => {
        if (causa?.name === 'AbortError') return;
        console.warn('No se pudieron cargar los sistemas', causa?.message);
        setError(causa?.message || 'No se pudieron cargar los sistemas.');
      })
      .finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, []);

  const filtrada = useMemo(() => listaSistema.filter((item) => {
    if (filtro.nombre && !normalizarTexto(item.nombre).includes(normalizarTexto(filtro.nombre))) return false;
    if (filtro.estado === 'activos') return Boolean(item.aparece_en_hu);
    if (filtro.estado === 'atencion') return requiereAtencion(item);
    return true;
  }), [listaSistema, filtro]);
  const pagina = usePaginacionLocal(filtrada);

  const columnas = [
    {
      titulo: 'Acciones',
      className: 'tabla-paginada__acciones',
      render: (item) => (
        <div className="acciones-historia">
          <BotonIconoComponent
            icon={Eye}
            etiqueta={`${item.pendientes > 0 || item.cambios > 0 ? 'Revisar' : 'Ver'} fuentes de ${item.nombre}`}
            onClick={() => navegar(`/mantenimiento/sistemas/${item.id}`)}
          />
        </div>
      ),
    },
    { titulo: 'Sistema', clave: 'nombre' },
    {
      titulo: 'Estado',
      render: (item) => {
        const estado = estadoSistema(item);
        return (
          <span className="tabla-paginada__estado">
            <InsigniaComponent variant={estado.variante}>{estado.texto}</InsigniaComponent>
            {(item.cambios > 0 || item.pendientes > 0) && (
              <span className="sistema__aviso">
                <AlertTriangle size={14} aria-hidden="true" />
                {[item.cambios > 0 && `${item.cambios} cambiaron en el código`, item.pendientes > 0 && `${item.pendientes} por revisar`]
                  .filter(Boolean).join(' · ')}
              </span>
            )}
          </span>
        );
      },
    },
    { titulo: 'Fecha de creación', className: 'tabla-paginada__fecha', render: (item) => fechaCorta(item.creado_en) },
  ];

  return (
    <div className="sistema">
      <TituloPaginaComponent
        title="Sistemas"
        description="Los sistemas que pueden recibir historias de usuario. Solo los publicados aparecen al crear una HU."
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
        <SelectorComponent label="Estado" id="filtro-sistema-estado" value={borrador.estado} options={OPCION_ESTADO}
          onChange={(evento) => setBorrador({ ...borrador, estado: evento.target.value })} />
      </FiltroBusquedaComponent>

      {error && <AlertaComponent type="danger" title="No se pudieron cargar los sistemas">{error}</AlertaComponent>}
      <TablaPaginadaComponent
        etiqueta="Sistemas"
        columnas={columnas}
        registros={pagina.registros}
        paginaInfo={pagina.paginaInfo}
        cargando={cargando}
        onCambiarPagina={pagina.cambiarPagina}
        onCambiarCantidad={pagina.cambiarCantidad}
        mensajeVacio="No hay sistemas que coincidan con los filtros."
      />
    </div>
  );
};
