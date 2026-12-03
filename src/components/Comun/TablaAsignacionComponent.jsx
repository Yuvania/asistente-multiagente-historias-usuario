import React, { useMemo, useState } from 'react';
import { CampoTextoComponent } from './CampoTextoComponent';
import { SelectorComponent } from './SelectorComponent';
import { AlertaComponent } from './AlertaComponent';
import { InsigniaComponent } from './InsigniaEstadoComponent';
import { FiltroBusquedaComponent } from './FiltroBusquedaComponent';
import { TablaPaginadaComponent } from './TablaPaginadaComponent';
import { usePaginacionLocal } from '../../hooks/usePaginacionLocal';
import { normalizarTexto } from '../../utils/paginacionHistoria';

const FILTRO_VACIO = Object.freeze({ nombre: '', asignacion: '' });

// Sección de asignación de una pantalla de detalle (roles de un usuario, acciones de un rol): todo el catálogo en
// orden alfabético, con su casilla y su estado. Se filtra por nombre y por asignación.
// lista: [{ id, nombre, descripcion? }] · asignado: lista de id · onAlternar(item, asignar): lo decide la pantalla
// (en Editar se guarda de una vez; en Crear queda pendiente hasta Guardar). Sin onAlternar es de solo lectura.
export const TablaAsignacionComponent = ({
  id, etiqueta, nombreColumna, lista = [], asignado = [], onAlternar, femenino = false, error = '',
}) => {
  const [borrador, setBorrador] = useState(FILTRO_VACIO);
  const [filtro, setFiltro] = useState(FILTRO_VACIO);
  const [ocupado, setOcupado] = useState(false);
  const conjunto = useMemo(() => new Set(asignado), [asignado]);
  const texto = femenino
    ? { si: 'Asignada', no: 'No asignada', todo: 'Todas', siPlural: 'Asignadas', noPlural: 'No asignadas' }
    : { si: 'Asignado', no: 'No asignado', todo: 'Todos', siPlural: 'Asignados', noPlural: 'No asignados' };
  const opcionAsignacion = [
    { value: '', label: texto.todo }, { value: 'asignada', label: texto.siPlural }, { value: 'no_asignada', label: texto.noPlural },
  ];

  const ordenada = useMemo(() => [...lista].sort((a, b) => a.nombre.localeCompare(b.nombre, 'es')), [lista]);
  const filtrada = useMemo(() => ordenada.filter((item) => {
    if (filtro.nombre && !normalizarTexto(item.nombre).includes(normalizarTexto(filtro.nombre))) return false;
    if (filtro.asignacion === 'asignada') return conjunto.has(item.id);
    if (filtro.asignacion === 'no_asignada') return !conjunto.has(item.id);
    return true;
    // El filtro de asignación se aplica con Buscar: marcar una casilla no saca la fila de la página.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [ordenada, filtro]);
  const pagina = usePaginacionLocal(filtrada);

  const alternar = async (item) => {
    setOcupado(true);
    try {
      await onAlternar(item, !conjunto.has(item.id));
    } finally {
      setOcupado(false);
    }
  };

  const columnas = [
    {
      titulo: 'Asignar',
      className: 'tabla-paginada__casilla',
      render: (item) => (
        <input
          type="checkbox"
          aria-label={`Asignar ${item.nombre}`}
          checked={conjunto.has(item.id)}
          disabled={!onAlternar || ocupado}
          onChange={() => alternar(item)}
        />
      ),
    },
    { titulo: nombreColumna, clave: 'nombre' },
    ...(lista.some((item) => item.descripcion)
      ? [{ titulo: 'Descripción', className: 'tabla-paginada__texto', render: (item) => item.descripcion || '—' }]
      : []),
    {
      titulo: 'Estado',
      render: (item) => (conjunto.has(item.id)
        ? <InsigniaComponent variant="aprobada">{texto.si}</InsigniaComponent>
        : <InsigniaComponent variant="borrador">{texto.no}</InsigniaComponent>),
    },
  ];

  return (
    <div className="mantenimiento">
      <p className="form-hint">{conjunto.size} de {lista.length} {femenino ? 'asignadas' : 'asignados'}.</p>
      {error && <AlertaComponent type="danger" title="No se pudo completar">{error}</AlertaComponent>}
      <FiltroBusquedaComponent
        etiqueta={`Filtros de ${etiqueta.toLowerCase()}`}
        onBuscar={() => setFiltro({ ...borrador })}
        onLimpiar={() => { setBorrador(FILTRO_VACIO); setFiltro(FILTRO_VACIO); }}
      >
        <CampoTextoComponent label={nombreColumna} id={`filtro-${id}-nombre`} value={borrador.nombre} maxLength={120}
          placeholder="Parte del nombre" onChange={(evento) => setBorrador({ ...borrador, nombre: evento.target.value })} />
        <SelectorComponent label="Asignación" id={`filtro-${id}-asignacion`} value={borrador.asignacion} options={opcionAsignacion}
          onChange={(evento) => setBorrador({ ...borrador, asignacion: evento.target.value })} />
      </FiltroBusquedaComponent>
      <TablaPaginadaComponent
        etiqueta={etiqueta}
        columnas={columnas}
        registros={pagina.registros}
        paginaInfo={pagina.paginaInfo}
        onCambiarPagina={pagina.cambiarPagina}
        onCambiarCantidad={pagina.cambiarCantidad}
        claveRegistro={(item) => item.id}
        mensajeVacio="No hay resultados con esos filtros."
      />
    </div>
  );
};
