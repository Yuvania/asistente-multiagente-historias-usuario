import React, { useMemo, useState } from 'react';
import { Pencil, PlusCircle, Trash2 } from 'lucide-react';
import { BotonComponent } from '../Comun/BotonComponent';
import { BotonIconoComponent } from '../Comun/BotonIconoComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { AreaTextoComponent } from '../Comun/AreaTextoComponent';
import { FiltroBusquedaComponent } from '../Comun/FiltroBusquedaComponent';
import { TablaPaginadaComponent } from '../Comun/TablaPaginadaComponent';
import { ModalComponent } from '../Comun/ModalComponent';
import { useConfirmacion } from '../Comun/ConfirmacionComponent';
import { useFiltro } from '../../hooks/useFiltro';
import { usePaginacionLocal } from '../../hooks/usePaginacionLocal';
import { sistemasApi } from '../../services/sistemasApi';
import { ETIQUETA_TIPO, NOMBRE_COLUMNA } from '../../utils/formatoSistema';
import { normalizarTexto } from '../../utils/paginacionHistoria';

// Agregar o editar un término o una regla: solo el nombre y la descripción (una fila de la tabla, en un modal).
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
      <CampoTextoComponent id={`fuente-titulo-${tipo}`} label={nombre} required maxLength={200} value={dato.titulo}
        onChange={(evento) => setDato({ ...dato, titulo: evento.target.value })} />
      <AreaTextoComponent id={`fuente-texto-${tipo}`} label="Descripción" required rows={4} maxLength={4000} value={dato.texto}
        onChange={(evento) => setDato({ ...dato, texto: evento.target.value })}
        hint={fuente?.origen === 'codigo' ? 'Al guardarlo queda como suyo: la revisión automática del código ya no lo cambia.' : undefined} />
      {error && <AlertaComponent type="danger" title="No se pudo guardar">{error}</AlertaComponent>}
    </ModalComponent>
  );
};

const FILTRO_VACIO = Object.freeze({ texto: '' });

// Sección «Glosario» o «Reglas» de un sistema. En Ver es de solo lectura; en Editar trae Crear y, por fila, Editar
// y Eliminar, que se guardan de una vez, sin esperar el Guardar de la página.
export const TablaFuenteSistemaComponent = ({ sistemaId, tipo, lista = [], editable = false, onCambio }) => {
  const confirmar = useConfirmacion();
  const filtroFuente = useFiltro(FILTRO_VACIO);
  const { borrador, filtro: { texto: filtro }, cambiar } = filtroFuente;
  const [dialogo, setDialogo] = useState(null); // { fuente } para editar o { fuente: null } para agregar
  const [error, setError] = useState('');
  const nombre = NOMBRE_COLUMNA[tipo];

  const filtrada = useMemo(() => lista.filter((fuente) => !filtro
    || normalizarTexto(fuente.titulo).includes(normalizarTexto(filtro))
    || normalizarTexto(fuente.texto).includes(normalizarTexto(filtro))), [lista, filtro]);
  const pagina = usePaginacionLocal(filtrada);

  const guardar = async (dato) => {
    try {
      if (dialogo.fuente) await sistemasApi.editarFuente(sistemaId, dialogo.fuente.id, dato);
      else await sistemasApi.crearFuente(sistemaId, { tipo, ...dato });
      setDialogo(null);
      setError('');
      await onCambio?.();
      return '';
    } catch (causa) {
      console.warn('No se pudo guardar la fuente', causa?.message);
      return causa?.message || 'No se pudo guardar.';
    }
  };

  const eliminar = async (fuente) => {
    const aceptado = await confirmar({
      titulo: `Eliminar ${nombre.toLowerCase()}`,
      mensaje: `Se eliminará «${fuente.titulo}». La revisión automática del código no lo vuelve a crear.`,
      textoConfirmar: 'Eliminar',
      textoCancelar: 'Conservar',
      peligro: true,
    });
    if (!aceptado) return;
    try {
      await sistemasApi.eliminarFuente(sistemaId, fuente.id);
      setError('');
      await onCambio?.();
    } catch (causa) {
      console.warn('No se pudo eliminar la fuente', causa?.message);
      setError(causa?.message || 'No se pudo eliminar.');
    }
  };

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
    { titulo: nombre, clave: 'titulo', className: 'sistema__termino' },
    { titulo: 'Descripción', clave: 'texto', className: 'tabla-paginada__texto' },
  ];

  return (
    <div className="sistema">
      {editable && (
        <div className="mantenimiento__crear">
          <BotonComponent variant="primary" icon={PlusCircle} onClick={() => setDialogo({ fuente: null })}>Crear</BotonComponent>
        </div>
      )}
      {error && <AlertaComponent type="danger" title="No se pudo completar">{error}</AlertaComponent>}
      <FiltroBusquedaComponent
        etiqueta={`Filtros de ${ETIQUETA_TIPO[tipo].toLowerCase()}`}
        onBuscar={filtroFuente.buscar}
        onLimpiar={filtroFuente.limpiar}
      >
        <CampoTextoComponent id={`filtro-fuente-${tipo}`} label={nombre} value={borrador.texto} maxLength={200}
          placeholder="Parte del nombre o de la descripción" onChange={cambiar('texto')} />
      </FiltroBusquedaComponent>
      <TablaPaginadaComponent
        etiqueta={ETIQUETA_TIPO[tipo]}
        columnas={columnas}
        registros={pagina.registros}
        paginaInfo={pagina.paginaInfo}
        onCambiarPagina={pagina.cambiarPagina}
        onCambiarCantidad={pagina.cambiarCantidad}
        mensajeVacio={filtro ? 'No hay resultados con ese filtro.' : 'Todavía no hay nada aquí.'}
      />
      {dialogo && <DialogoFuente tipo={tipo} fuente={dialogo.fuente} onCerrar={() => setDialogo(null)} onGuardar={guardar} />}
    </div>
  );
};
