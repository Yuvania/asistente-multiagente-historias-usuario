import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertTriangle, Plus } from 'lucide-react';
import { TituloPaginaComponent } from '../Comun/TituloPaginaComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { Permitido } from '../Sesion/SesionContext';
import { ACCION } from '../../config/acciones';
import { sistemasApi } from '../../services/sistemasApi';
import { estadoSistema, textoFuente } from '../../utils/formatoSistema';

// Mantenimiento › Sistemas: los sistemas que pueden recibir HU, con sus fuentes aprobadas y lo que falta revisar.
const listaFiltro = [
  { id: 'todos', etiqueta: 'Todos' },
  { id: 'activos', etiqueta: 'Activos' },
  { id: 'atencion', etiqueta: 'Requieren atención' },
];

export const ListaSistemaComponent = () => {
  const navegar = useNavigate();
  const [listaSistema, setListaSistema] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');
  const [filtro, setFiltro] = useState('todos');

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

  const requiereAtencion = (item) => !item.aparece_en_hu || item.pendientes > 0 || item.cambios > 0;
  const listaVisible = useMemo(() => listaSistema.filter((item) => (
    filtro === 'todos' || (filtro === 'activos' ? item.aparece_en_hu : requiereAtencion(item))
  )), [listaSistema, filtro]);
  const conteo = {
    todos: listaSistema.length,
    activos: listaSistema.filter((item) => item.aparece_en_hu).length,
    atencion: listaSistema.filter(requiereAtencion).length,
  };

  return (
    <div className="sistema">
      <TituloPaginaComponent
        title="Sistemas"
        description="Los sistemas que pueden recibir historias de usuario. Cada uno tiene su código y sus propias fuentes de conocimiento."
        action={(
          <Permitido accion={ACCION.SISTEMA_ADMINISTRAR}>
            <BotonComponent icon={Plus} onClick={() => navegar('/mantenimiento/sistemas/nuevo')}>Registrar sistema</BotonComponent>
          </Permitido>
        )}
      />
      <AlertaComponent type="info">
        Al crear una historia de usuario solo aparecen los sistemas <strong>publicados</strong>. Los agentes usan
        las fuentes aprobadas; lo nuevo que se detecte en el código espera su revisión.
      </AlertaComponent>

      <div className="sistema__filtros" role="group" aria-label="Filtrar sistemas">
        {listaFiltro.map((opcion) => (
          <button
            key={opcion.id}
            type="button"
            className={`sistema__filtro ${filtro === opcion.id ? 'sistema__filtro--activo' : ''}`}
            aria-pressed={filtro === opcion.id}
            onClick={() => setFiltro(opcion.id)}
          >
            {opcion.etiqueta} ({conteo[opcion.id]})
          </button>
        ))}
      </div>

      {error && <AlertaComponent type="danger" title="No se pudieron cargar los sistemas">{error}</AlertaComponent>}
      <div className="mantenimiento__tabla-envoltura">
        <table className="mantenimiento__tabla">
          <thead>
            <tr><th>Sistema</th><th>Repositorio de código</th><th>Fuentes aprobadas</th><th>Estado</th><th><span className="sr-only">Acciones</span></th></tr>
          </thead>
          <tbody>
            {cargando && <tr><td colSpan={5} className="form-hint">Cargando sistemas…</td></tr>}
            {!cargando && listaVisible.length === 0 && (
              <tr><td colSpan={5} className="form-hint">No hay sistemas que coincidan con el filtro.</td></tr>
            )}
            {listaVisible.map((item) => {
              const estado = estadoSistema(item);
              return (
                <tr key={item.id}>
                  <td>
                    <div className="sistema__nombre">{item.nombre}</div>
                    {item.descripcion && <div className="mantenimiento__secundario">{item.descripcion}</div>}
                  </td>
                  <td>
                    <div className="sistema__codigo">{item.repositorio_url}</div>
                    <div className="mantenimiento__secundario">Rama {item.rama || 'main'}</div>
                  </td>
                  <td>
                    <div>{textoFuente(item.resumen)}</div>
                    {(item.cambios > 0 || item.pendientes > 0) && (
                      <div className="sistema__aviso">
                        <AlertTriangle size={14} aria-hidden="true" />
                        {[item.cambios > 0 && `${item.cambios} cambiaron en el código`, item.pendientes > 0 && `${item.pendientes} por revisar`]
                          .filter(Boolean).join(' · ')}
                      </div>
                    )}
                  </td>
                  <td>
                    <InsigniaComponent variant={estado.variante}>{estado.texto}</InsigniaComponent>
                    <div className="mantenimiento__secundario">{item.aparece_en_hu ? 'Aparece al crear HU' : 'No aparece al crear HU'}</div>
                  </td>
                  <td>
                    <Link className="btn btn--outline btn--sm" to={`/mantenimiento/sistemas/${item.id}`}>
                      {item.pendientes > 0 || item.cambios > 0 ? 'Revisar fuentes' : 'Ver fuentes'}
                    </Link>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};
