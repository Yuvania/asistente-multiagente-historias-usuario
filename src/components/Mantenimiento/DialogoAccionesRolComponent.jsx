import React, { useMemo, useState } from 'react';
import { ModalComponent } from '../Comun/ModalComponent';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { SelectorComponent } from '../Comun/SelectorComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { FiltroBusquedaComponent } from '../Comun/FiltroBusquedaComponent';
import { TablaPaginadaComponent } from '../Comun/TablaPaginadaComponent';
import { usePaginacionLocal } from '../../hooks/usePaginacionLocal';
import { mantenimientoApi } from '../../services/seguridadApi';
import { normalizarTexto } from '../../utils/paginacionHistoria';

const FILTRO_VACIO = Object.freeze({ nombre: '', asignacion: '' });
const OPCION_ASIGNACION = [
  { value: '', label: 'Todas' }, { value: 'asignada', label: 'Asignadas' }, { value: 'no_asignada', label: 'No asignadas' },
];

// Acciones de un rol: todas las acciones del catálogo, en orden alfabético, con su casilla y su estado
// (Asignada / No asignada). Se filtra por nombre y por asignación; lo marcado se conserva al cambiar de página
// y Guardar envía todo de una vez.
export const DialogoAccionesRolComponent = ({ rol, listaAccion, editable, onCerrar, onGuardado }) => {
  const [marcada, setMarcada] = useState(() => new Set(rol.acciones ?? []));
  const [borrador, setBorrador] = useState(FILTRO_VACIO);
  const [filtro, setFiltro] = useState(FILTRO_VACIO);
  const [error, setError] = useState('');
  const [guardando, setGuardando] = useState(false);

  const ordenada = useMemo(
    () => [...listaAccion].sort((a, b) => a.nombre.localeCompare(b.nombre, 'es')),
    [listaAccion],
  );
  const filtrada = useMemo(() => ordenada.filter((accion) => {
    if (filtro.nombre && !normalizarTexto(accion.nombre).includes(normalizarTexto(filtro.nombre))) return false;
    if (filtro.asignacion === 'asignada') return marcada.has(accion.codigo);
    if (filtro.asignacion === 'no_asignada') return !marcada.has(accion.codigo);
    return true;
    // El filtro de asignación se aplica con Buscar: marcar una casilla no saca la fila de la página.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [ordenada, filtro]);
  const pagina = usePaginacionLocal(filtrada);

  const alternar = (codigo) => setMarcada((actual) => {
    const siguiente = new Set(actual);
    if (siguiente.has(codigo)) siguiente.delete(codigo);
    else siguiente.add(codigo);
    return siguiente;
  });

  const guardar = async () => {
    setGuardando(true);
    setError('');
    try {
      const guardado = await mantenimientoApi.actualizarRol(rol.id, { acciones: [...marcada] });
      await onGuardado(guardado);
    } catch (fallo) {
      console.error('No se pudieron guardar las acciones del rol:', fallo);
      setError(fallo?.message || 'No se pudieron guardar las acciones del rol.');
    } finally {
      setGuardando(false);
    }
  };

  const columnas = [
    {
      titulo: 'Acciones',
      className: 'tabla-paginada__casilla',
      render: (accion) => (
        <input
          type="checkbox"
          aria-label={`Asignar ${accion.nombre}`}
          checked={marcada.has(accion.codigo)}
          disabled={!editable}
          onChange={() => alternar(accion.codigo)}
        />
      ),
    },
    { titulo: 'Nombre de la acción', clave: 'nombre' },
    {
      titulo: 'Estado',
      render: (accion) => (marcada.has(accion.codigo)
        ? <InsigniaComponent variant="aprobada">Asignada</InsigniaComponent>
        : <InsigniaComponent variant="borrador">No asignada</InsigniaComponent>),
    },
  ];

  return (
    <ModalComponent
      titulo={`Acciones del rol: ${rol.nombre}`}
      subtitulo={`${marcada.size} de ${listaAccion.length} acciones asignadas.${editable ? ' Marque o desmarque y guarde.' : ''}`}
      onCerrar={onCerrar}
      pie={editable ? (
        <>
          <BotonComponent variant="secondary" onClick={onCerrar} disabled={guardando}>Cancelar</BotonComponent>
          <BotonComponent variant="primary" onClick={guardar} disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar'}</BotonComponent>
        </>
      ) : <BotonComponent variant="secondary" onClick={onCerrar}>Cerrar</BotonComponent>}
    >
      <FiltroBusquedaComponent
        etiqueta="Filtros de acciones"
        onBuscar={() => setFiltro({ ...borrador })}
        onLimpiar={() => { setBorrador(FILTRO_VACIO); setFiltro(FILTRO_VACIO); }}
      >
        <CampoTextoComponent label="Nombre de la acción" id="filtro-accion-nombre" value={borrador.nombre} maxLength={120}
          placeholder="Parte del nombre" onChange={(evento) => setBorrador({ ...borrador, nombre: evento.target.value })} />
        <SelectorComponent label="Asignación" id="filtro-accion-asignacion" value={borrador.asignacion} options={OPCION_ASIGNACION}
          onChange={(evento) => setBorrador({ ...borrador, asignacion: evento.target.value })} />
      </FiltroBusquedaComponent>

      <TablaPaginadaComponent
        etiqueta="Acciones del rol"
        columnas={columnas}
        registros={pagina.registros}
        paginaInfo={pagina.paginaInfo}
        onCambiarPagina={pagina.cambiarPagina}
        onCambiarCantidad={pagina.cambiarCantidad}
        claveRegistro={(accion) => accion.codigo}
        mensajeVacio="No hay acciones que coincidan con los filtros."
      />
      {error && <AlertaComponent type="danger" title="No se pudo guardar">{error}</AlertaComponent>}
    </ModalComponent>
  );
};
