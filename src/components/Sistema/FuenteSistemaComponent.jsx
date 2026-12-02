import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Pencil, PlusCircle, RefreshCw, Trash2 } from 'lucide-react';
import { TituloPaginaComponent } from '../Comun/TituloPaginaComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { BotonIconoComponent } from '../Comun/BotonIconoComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { AreaTextoComponent } from '../Comun/AreaTextoComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { FiltroBusquedaComponent } from '../Comun/FiltroBusquedaComponent';
import { TablaPaginadaComponent } from '../Comun/TablaPaginadaComponent';
import { ModalComponent } from '../Comun/ModalComponent';
import { CargandoComponent } from '../Comun/CargandoComponent';
import { useConfirmacion } from '../Comun/ConfirmacionComponent';
import { usePaginacionLocal } from '../../hooks/usePaginacionLocal';
import { Permitido, useSesion } from '../Sesion/SesionContext';
import { ACCION } from '../../config/acciones';
import { sistemasApi } from '../../services/sistemasApi';
import { ETIQUETA_TIPO, NOMBRE_COLUMNA, estadoSistema, textoFuente, textoRevision } from '../../utils/formatoSistema';
import { normalizarTexto } from '../../utils/paginacionHistoria';

const LISTA_TIPO = ['glosario', 'regla'];

// Agregar o editar un término (o una regla, o un módulo): solo el nombre y la descripción.
const DialogoFuente = ({ tipo, fuente, onCerrar, onGuardar }) => {
  const [dato, setDato] = useState({ titulo: fuente?.titulo ?? '', texto: fuente?.texto ?? '' });
  const [error, setError] = useState('');
  const [guardando, setGuardando] = useState(false);
  const nombre = NOMBRE_COLUMNA[tipo];

  const guardar = async () => {
    if (dato.titulo.trim().length < 2 || dato.texto.trim().length < 3) {
      setError(`Escriba el ${nombre.toLowerCase()} y su descripción.`);
      return;
    }
    setGuardando(true);
    setError('');
    const fallo = await onGuardar(dato);
    if (fallo) {
      setError(fallo);
      setGuardando(false);
    }
  };

  return (
    <ModalComponent
      titulo={`${fuente ? 'Editar' : 'Agregar'} ${nombre.toLowerCase()}`}
      ancho="pequeno"
      onCerrar={onCerrar}
      comoFormulario
      onEnviar={guardar}
      pie={(
        <>
          <BotonComponent variant="secondary" onClick={onCerrar} disabled={guardando}>Cancelar</BotonComponent>
          <BotonComponent type="submit" variant="primary" disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar'}</BotonComponent>
        </>
      )}
    >
      <CampoTextoComponent id="fuente-titulo" label={nombre} required maxLength={200} value={dato.titulo}
        onChange={(evento) => setDato({ ...dato, titulo: evento.target.value })} />
      <AreaTextoComponent id="fuente-texto" label="Descripción" required rows={4} maxLength={4000} value={dato.texto}
        onChange={(evento) => setDato({ ...dato, texto: evento.target.value })}
        hint={fuente?.origen === 'codigo' ? 'Al guardarlo queda como suyo: revisar el código ya no lo cambia.' : undefined} />
      {error && <AlertaComponent type="danger" title="No se pudo guardar">{error}</AlertaComponent>}
    </ModalComponent>
  );
};

// Detalle de un sistema: datos generales y sus fuentes (glosario y reglas), las mismas que consultan los agentes
// en las HU de este sistema. Se generan solas desde el código y quedan vigentes: no hay nada que aprobar. La
// persona puede editarlas, eliminarlas o agregar las suyas; «Revisar el código» actualiza lo generado y no toca lo suyo.
export const FuenteSistemaComponent = () => {
  const { id } = useParams();
  const navegar = useNavigate();
  const ubicacion = useLocation();
  const { puede } = useSesion();
  const confirmar = useConfirmacion();
  const [sistema, setSistema] = useState(null);
  const [tipo, setTipo] = useState('glosario');
  const [borrador, setBorrador] = useState('');
  const [filtro, setFiltro] = useState('');
  const [dialogo, setDialogo] = useState(null); // { fuente } para editar o { fuente: null } para agregar
  const [error, setError] = useState('');
  const [aviso, setAviso] = useState(ubicacion.state?.revision ?? null);
  const [ocupado, setOcupado] = useState(false);
  const editable = puede(ACCION.SISTEMA_FUENTE_APROBAR);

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

  const listaFuente = useMemo(
    () => (sistema?.fuentes?.[tipo] ?? []).filter((fuente) => !filtro
      || normalizarTexto(fuente.titulo).includes(normalizarTexto(filtro))
      || normalizarTexto(fuente.texto).includes(normalizarTexto(filtro))),
    [sistema, tipo, filtro],
  );
  const pagina = usePaginacionLocal(listaFuente);

  const revisar = async () => {
    setOcupado(true);
    setError('');
    try {
      const resultado = await sistemasApi.revisarCodigo(id);
      setSistema(resultado);
      setAviso(resultado.revision);
    } catch (causa) {
      console.warn('No se pudo leer el código', causa?.message);
      setError(causa?.message || 'No se pudo leer el código.');
    } finally {
      setOcupado(false);
    }
  };

  const guardar = async (dato) => {
    try {
      if (dialogo.fuente) await sistemasApi.editarFuente(id, dialogo.fuente.id, dato);
      else await sistemasApi.crearFuente(id, { tipo, ...dato });
      setDialogo(null);
      setAviso(null);
      await cargar();
      return '';
    } catch (causa) {
      console.warn('No se pudo guardar la fuente', causa?.message);
      return causa?.message || 'No se pudo guardar.';
    }
  };

  const eliminar = async (fuente) => {
    const aceptado = await confirmar({
      titulo: `Eliminar ${NOMBRE_COLUMNA[tipo].toLowerCase()}`,
      mensaje: `Se eliminará «${fuente.titulo}». Revisar el código no lo vuelve a crear.`,
      textoConfirmar: 'Eliminar',
      textoCancelar: 'Conservar',
      peligro: true,
    });
    if (!aceptado) return;
    try {
      await sistemasApi.eliminarFuente(id, fuente.id);
      await cargar();
    } catch (causa) {
      console.warn('No se pudo eliminar la fuente', causa?.message);
      setError(causa?.message || 'No se pudo eliminar.');
    }
  };

  if (!sistema) {
    return (
      <div className="sistema">
        <TituloPaginaComponent title="Sistema" />
        {error ? <AlertaComponent type="danger" title="No se pudo cargar el sistema">{error}</AlertaComponent>
          : <CargandoComponent texto="Cargando el sistema" />}
      </div>
    );
  }

  const columnas = [
    ...(editable ? [{
      titulo: 'Acciones',
      className: 'tabla-paginada__acciones',
      render: (fuente) => (
        <div className="acciones-historia">
          <BotonIconoComponent icon={Pencil} etiqueta={`Editar ${fuente.titulo}`} onClick={() => setDialogo({ fuente })} />
          <BotonIconoComponent icon={Trash2} variant="danger" etiqueta={`Eliminar ${fuente.titulo}`} onClick={() => eliminar(fuente)} />
        </div>
      ),
    }] : []),
    { titulo: NOMBRE_COLUMNA[tipo], clave: 'titulo', className: 'sistema__termino' },
    { titulo: 'Descripción', clave: 'texto', className: 'tabla-paginada__texto' },
  ];

  return (
    <div className="sistema">
      <TituloPaginaComponent
        title={`Fuentes de ${sistema.nombre}`}
        description="El glosario y las reglas se generan desde el código y son los que consultan los agentes en las HU de este sistema. Revise que estén bien: puede editarlos, eliminarlos o agregar los suyos."
        action={(
          <div className="sistema__acciones">
            <BotonComponent variant="secondary" icon={ArrowLeft} onClick={() => navegar('/mantenimiento/sistemas')}>Volver</BotonComponent>
            <Permitido accion={ACCION.SISTEMA_ADMINISTRAR}>
              <BotonComponent variant="outline" icon={RefreshCw} disabled={ocupado} onClick={revisar}>
                {ocupado ? 'Revisando…' : 'Revisar el código'}
              </BotonComponent>
            </Permitido>
          </div>
        )}
      />

      {aviso?.aviso && <AlertaComponent type="warning" title="Revisión del código">{aviso.aviso}</AlertaComponent>}
      {aviso && !aviso.aviso && <AlertaComponent type="info" title="Código revisado">{textoRevision(aviso)}</AlertaComponent>}
      {error && <AlertaComponent type="danger" title="No se pudo completar">{error}</AlertaComponent>}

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
            <dt>Fuentes</dt>
            <dd>{textoFuente(sistema.resumen)}</dd>
          </div>
          <div className="detalle-datos__campo detalle-datos__campo--ancho">
            <dt>Repositorio de código</dt>
            <dd><span className="sistema__codigo">{sistema.repositorio_url}</span> · rama {sistema.rama || 'main'}
              {sistema.revisado_en && ` · revisado el ${new Date(sistema.revisado_en).toLocaleString('es-CR')}`}</dd>
          </div>
        </dl>
      </section>

      <div role="tablist" aria-label="Tipo de fuente" className="sistema__pestanas">
        {LISTA_TIPO.map((valor) => (
          <button key={valor} type="button" role="tab" aria-selected={tipo === valor}
            className={`sistema__pestana ${tipo === valor ? 'sistema__pestana--activa' : ''}`}
            onClick={() => { setTipo(valor); setBorrador(''); setFiltro(''); }}>
            {ETIQUETA_TIPO[valor]} ({(sistema.fuentes?.[valor] ?? []).length})
          </button>
        ))}
      </div>

      {editable && (
        <div className="mantenimiento__crear">
          <BotonComponent variant="primary" icon={PlusCircle} onClick={() => setDialogo({ fuente: null })}>Crear</BotonComponent>
        </div>
      )}
      <FiltroBusquedaComponent
        etiqueta={`Filtros de ${ETIQUETA_TIPO[tipo].toLowerCase()}`}
        onBuscar={() => setFiltro(borrador)}
        onLimpiar={() => { setBorrador(''); setFiltro(''); }}
      >
        <CampoTextoComponent id="filtro-fuente" label={NOMBRE_COLUMNA[tipo]} value={borrador} maxLength={200}
          placeholder="Parte del nombre o de la descripción" onChange={(evento) => setBorrador(evento.target.value)} />
      </FiltroBusquedaComponent>

      <TablaPaginadaComponent
        etiqueta={ETIQUETA_TIPO[tipo]}
        columnas={columnas}
        registros={pagina.registros}
        paginaInfo={pagina.paginaInfo}
        onCambiarPagina={pagina.cambiarPagina}
        onCambiarCantidad={pagina.cambiarCantidad}
        mensajeVacio={filtro ? 'No hay resultados con ese filtro.' : 'Todavía no hay nada aquí. Revise el código o agréguelo a mano.'}
      />

      {dialogo && <DialogoFuente tipo={tipo} fuente={dialogo.fuente} onCerrar={() => setDialogo(null)} onGuardar={guardar} />}
    </div>
  );
};
