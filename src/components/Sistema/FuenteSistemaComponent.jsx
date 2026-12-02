import React, { useCallback, useEffect, useState } from 'react';
import { useLocation, useParams } from 'react-router-dom';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { TituloPaginaComponent } from '../Comun/TituloPaginaComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { AreaTextoComponent } from '../Comun/AreaTextoComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { Permitido, useSesion } from '../Sesion/SesionContext';
import { ACCION } from '../../config/acciones';
import { sistemasApi } from '../../services/sistemasApi';
import { ESTADO_FUENTE, ETIQUETA_TIPO, estadoSistema, textoFuente } from '../../utils/formatoSistema';
import { CargandoComponent } from '../Comun/CargandoComponent';

// Fuentes de un sistema: lo que se propuso desde el código, para aprobar, editar o descartar, y publicar.
const LISTA_TIPO = ['regla', 'glosario', 'modulo'];

const Indicador = ({ etiqueta, resumen, detalle }) => (
  <div className="sistema__indicador">
    <span className="mantenimiento__secundario">{etiqueta}</span>
    <strong>{resumen?.aprobadas ?? 0} de {resumen?.total ?? 0}</strong>
    <span className="mantenimiento__secundario">{detalle}</span>
  </div>
);

const FilaFuente = ({ fuente, puedeDecidir, alDecidir, ocupado }) => {
  const [edicion, setEdicion] = useState(null);
  const estado = ESTADO_FUENTE[fuente.estado] ?? { texto: fuente.estado, variante: 'borrador' };
  const decidir = (accion, extra = {}) => alDecidir(fuente, accion, extra).then((ok) => { if (ok) setEdicion(null); });
  const [ruta, simbolo] = String(fuente.evidencia ?? '').split(' · ');

  return (
    <tr className={fuente.estado === 'cambio' ? 'sistema__fila-cambio' : ''}>
      <td><span className="sistema__clave">{fuente.clave}</span></td>
      <td>
        {edicion ? (
          <div className="sistema__edicion">
            <CampoTextoComponent id={`titulo-${fuente.id}`} label="Título" value={edicion.titulo} maxLength={200}
              onChange={(e) => setEdicion({ ...edicion, titulo: e.target.value })} />
            <AreaTextoComponent id={`texto-${fuente.id}`} label="Texto" rows={3} value={edicion.texto} maxLength={4000}
              onChange={(e) => setEdicion({ ...edicion, texto: e.target.value })} />
            <div className="mantenimiento__botones">
              <BotonComponent variant="outline" size="sm" onClick={() => setEdicion(null)} disabled={ocupado}>Cancelar</BotonComponent>
              <BotonComponent variant="secondary" size="sm" disabled={ocupado} onClick={() => decidir('editar', edicion)}>Guardar texto</BotonComponent>
            </div>
          </div>
        ) : (
          <>
            <div className="sistema__nombre">{fuente.titulo}</div>
            <div>{fuente.texto}</div>
            {fuente.estado === 'cambio' && (
              <div className="sistema__cambio">
                <AlertTriangle size={14} aria-hidden="true" />
                El código ahora dice <strong>{fuente.valor_codigo}</strong> (aprobado: {fuente.valor ?? '—'}).
              </div>
            )}
          </>
        )}
      </td>
      <td>
        <div className="sistema__clave">{simbolo || ruta}</div>
        {simbolo && <div className="sistema__ruta">{ruta}</div>}
      </td>
      <td className="sistema__numero">{fuente.confianza} %</td>
      <td><InsigniaComponent variant={estado.variante}>{estado.texto}</InsigniaComponent></td>
      <td>
        {puedeDecidir && !edicion && (
          <div className="sistema__acciones">
            {fuente.estado === 'cambio' ? (
              <>
                <BotonComponent size="sm" variant="secondary" disabled={ocupado} onClick={() => decidir('aceptar_cambio')}>Aceptar cambio</BotonComponent>
                <BotonComponent size="sm" variant="outline" disabled={ocupado} onClick={() => decidir('mantener')}>Mantener texto</BotonComponent>
              </>
            ) : (
              <>
                {fuente.estado !== 'aprobada' && (
                  <BotonComponent size="sm" variant="secondary" disabled={ocupado} onClick={() => decidir('aprobar')}>Aprobar</BotonComponent>
                )}
                <BotonComponent size="sm" variant="outline" disabled={ocupado}
                  onClick={() => setEdicion({ titulo: fuente.titulo, texto: fuente.texto })}>Editar</BotonComponent>
                {fuente.estado !== 'descartada' && (
                  <BotonComponent size="sm" variant="outline" disabled={ocupado} onClick={() => decidir('descartar')}
                    aria-label={`Descartar ${fuente.titulo}`}>Descartar</BotonComponent>
                )}
              </>
            )}
          </div>
        )}
      </td>
    </tr>
  );
};

export const FuenteSistemaComponent = () => {
  const { id } = useParams();
  const ubicacion = useLocation();
  const { puede } = useSesion();
  const [sistema, setSistema] = useState(null);
  const [tipo, setTipo] = useState('regla');
  const [error, setError] = useState('');
  const [aviso, setAviso] = useState(ubicacion.state?.revision ?? null);
  const [ocupado, setOcupado] = useState(false);
  const [publicado, setPublicado] = useState(false);

  const cargar = useCallback((signal) => sistemasApi.obtener(id, { signal })
    .then(setSistema)
    .catch((causa) => {
      if (causa?.name === 'AbortError') return;
      console.warn('No se pudo cargar el sistema', causa?.message);
      setError(causa?.message || 'No se pudo cargar el sistema.');
    }), [id]);

  useEffect(() => {
    const control = new AbortController();
    cargar(control.signal);
    return () => control.abort();
  }, [cargar]);

  const ejecutar = async (accion, mensajeError) => {
    setOcupado(true);
    setError('');
    try {
      return await accion();
    } catch (causa) {
      console.warn(mensajeError, causa?.message);
      setError(causa?.message || mensajeError);
      return null;
    } finally {
      setOcupado(false);
    }
  };

  const alDecidir = async (fuente, accion, extra) => {
    const resultado = await ejecutar(() => sistemasApi.decidir(id, fuente.id, { accion, ...extra }), 'No se pudo guardar la decisión.');
    if (resultado) {
      setPublicado(false);
      await cargar();
    }
    return Boolean(resultado);
  };

  const revisar = async () => {
    const resultado = await ejecutar(() => sistemasApi.revisarCodigo(id), 'No se pudo leer el código.');
    if (resultado) {
      setSistema(resultado);
      setAviso(resultado.revision);
    }
  };

  const publicar = async () => {
    const resultado = await ejecutar(() => sistemasApi.publicar(id), 'No se pudo publicar.');
    if (resultado) {
      setSistema(resultado);
      setPublicado(true);
    }
  };

  if (!sistema) {
    return (
      <div className="sistema">
        <TituloPaginaComponent title="Fuentes del sistema" />
        {error ? <AlertaComponent type="danger" title="No se pudo cargar el sistema">{error}</AlertaComponent>
          : <CargandoComponent texto="Cargando el sistema" />}
      </div>
    );
  }

  const pendiente = sistema.pendientes + sistema.cambios;
  const listaFuente = sistema.fuentes?.[tipo] ?? [];
  const puedeDecidir = puede(ACCION.SISTEMA_FUENTE_APROBAR);

  return (
    <div className="sistema">
      <TituloPaginaComponent
        title={`Fuentes de ${sistema.nombre}`}
        description="Lo que se propuso a partir del código. Solo lo aprobado lo usan el Analista y el Asesor Técnico."
        action={(
          <div className="sistema__acciones">
            <Permitido accion={ACCION.SISTEMA_ADMINISTRAR}>
              <BotonComponent variant="outline" icon={RefreshCw} disabled={ocupado} onClick={revisar}>Revisar el código</BotonComponent>
            </Permitido>
            <Permitido accion={ACCION.SISTEMA_FUENTE_APROBAR}>
              <BotonComponent disabled={ocupado || pendiente > 0} onClick={publicar}
                title={pendiente > 0 ? 'Revise primero las fuentes pendientes' : undefined}>
                {sistema.aparece_en_hu ? 'Publicar cambios' : 'Publicar sistema'}
              </BotonComponent>
            </Permitido>
          </div>
        )}
      />

      {aviso?.aviso && <AlertaComponent type="warning" title="Revisión del código">{aviso.aviso}</AlertaComponent>}
      {aviso && !aviso.aviso && (
        <AlertaComponent type="info" title="Código revisado">
          {aviso.nuevas} propuestas nuevas y {aviso.cambios} reglas que cambiaron en el código.
        </AlertaComponent>
      )}
      {sistema.cambios > 0 && (
        <AlertaComponent type="warning" title={`${sistema.cambios} fuentes cambiaron en el código`}>
          Mientras no las revise, los agentes siguen usando la versión aprobada.
        </AlertaComponent>
      )}
      {publicado && <AlertaComponent type="success">Publicado. El sistema aparece al crear una historia de usuario.</AlertaComponent>}
      {error && <AlertaComponent type="danger" title="No se pudo completar">{error}</AlertaComponent>}

      <div className="sistema__indicadores">
        <Indicador etiqueta="Reglas vigentes" resumen={sistema.resumen?.regla} detalle="aprobadas; cada una con su archivo" />
        <Indicador etiqueta="Glosario" resumen={sistema.resumen?.glosario} detalle="términos aprobados" />
        <Indicador etiqueta="Mapa de módulos" resumen={sistema.resumen?.modulo} detalle="módulos aprobados" />
      </div>
      <section className="card detalle-datos" aria-labelledby="sistema-datos-titulo">
        <h2 id="sistema-datos-titulo" className="detalle-datos__titulo">Datos generales</h2>
        <dl className="detalle-datos__lista">
          <div className="detalle-datos__campo">
            <dt>Sistema</dt>
            <dd>{sistema.nombre}</dd>
          </div>
          <div className="detalle-datos__campo">
            <dt>Estado</dt>
            <dd><InsigniaComponent variant={estadoSistema(sistema).variante}>{estadoSistema(sistema).texto}</InsigniaComponent></dd>
          </div>
          <div className="detalle-datos__campo">
            <dt>Al crear una HU</dt>
            <dd>{sistema.aparece_en_hu ? 'Aparece' : 'Aún no aparece'}</dd>
          </div>
          <div className="detalle-datos__campo detalle-datos__campo--ancho">
            <dt>Repositorio de código</dt>
            <dd><span className="sistema__codigo">{sistema.repositorio_url}</span> · rama {sistema.rama || 'main'}
              {sistema.revisado_en && ` · revisado el ${new Date(sistema.revisado_en).toLocaleString('es-CR')}`}</dd>
          </div>
          <div className="detalle-datos__campo detalle-datos__campo--ancho">
            <dt>Fuentes aprobadas</dt>
            <dd>{textoFuente(sistema.resumen)}</dd>
          </div>
        </dl>
      </section>

      <div role="tablist" aria-label="Tipo de fuente" className="sistema__pestanas">
        {LISTA_TIPO.map((valor) => {
          const cantidad = (sistema.fuentes?.[valor] ?? []).filter((f) => f.estado === 'por_revisar' || f.estado === 'cambio').length;
          return (
            <button key={valor} type="button" role="tab" aria-selected={tipo === valor}
              className={`sistema__pestana ${tipo === valor ? 'sistema__pestana--activa' : ''}`} onClick={() => setTipo(valor)}>
              {ETIQUETA_TIPO[valor]} ({(sistema.fuentes?.[valor] ?? []).length}){cantidad > 0 && <span className="sistema__pendiente">{cantidad}</span>}
            </button>
          );
        })}
      </div>

      <div className="mantenimiento__tabla-envoltura">
        <table className="mantenimiento__tabla sistema__tabla">
          <thead>
            <tr><th>Clave</th><th>Propuesta</th><th>Evidencia en el código</th><th>Confianza</th><th>Estado</th><th><span className="sr-only">Acciones</span></th></tr>
          </thead>
          <tbody>
            {listaFuente.length === 0 && <tr><td colSpan={6} className="form-hint">No hay fuentes de este tipo.</td></tr>}
            {listaFuente.map((fuente) => (
              <FilaFuente key={fuente.id} fuente={fuente} puedeDecidir={puedeDecidir} alDecidir={alDecidir} ocupado={ocupado} />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
