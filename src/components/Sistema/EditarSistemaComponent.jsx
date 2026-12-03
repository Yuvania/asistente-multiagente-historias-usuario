import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { CargandoComponent } from '../Comun/CargandoComponent';
import { EncabezadoDetalleComponent } from '../Comun/EncabezadoDetalleComponent';
import { SeccionesConPestanasComponent } from '../Comun/SeccionesComponent';
import { useSistema } from '../../hooks/useSistema';
import { useSesion } from '../Sesion/SesionContext';
import { ACCION } from '../../config/acciones';
import { sistemasApi } from '../../services/sistemasApi';
import { textoRevision, validarRepositorio } from '../../utils/formatoSistema';
import { DATO_VACIO, FormularioSistemaComponent } from './DatosSistemaComponent';
import { TablaFuenteSistemaComponent } from './TablaFuenteSistemaComponent';
import { AvisoCodigoSistemaComponent, auditoriaSistema } from './DetalleSistemaComponent';

const LISTADO = '/mantenimiento/sistemas';
const FORMULARIO = 'formulario-sistema';

// Sistemas › Editar: las mismas secciones que Ver, editables. «Guardar» guarda los datos generales;
// el glosario y las reglas se guardan de una vez al confirmar cada fila. Si cambia el repositorio o la rama, el
// código se vuelve a leer al guardar.
export const EditarSistemaComponent = () => {
  const { id } = useParams();
  const navegar = useNavigate();
  const { puede } = useSesion();
  const { sistema, error: errorCarga, recargar } = useSistema(id);
  const [dato, setDato] = useState(null);
  const [tocado, setTocado] = useState(false);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState('');
  const puedeDatos = puede(ACCION.SISTEMA_ADMINISTRAR);
  const puedeFuentes = puede(ACCION.SISTEMA_FUENTE_APROBAR);

  // Los datos se toman una sola vez, al abrir: recargar las tablas no pisa lo que la persona está escribiendo.
  useEffect(() => {
    if (sistema && dato === null) {
      setDato({
        ...DATO_VACIO, nombre: sistema.nombre ?? '', descripcion: sistema.descripcion ?? '',
        repositorio_url: sistema.repositorio_url ?? '', rama: sistema.rama || 'main',
      });
    }
  }, [sistema, dato]);

  if (!sistema || !dato) {
    return (
      <div className="sistema">
        <EncabezadoDetalleComponent etiqueta="Editar sistema" titulo="Sistema" onVolver={() => navegar(LISTADO)} />
        {errorCarga ? <AlertaComponent type="danger" title="No se pudo cargar el sistema">{errorCarga}</AlertaComponent>
          : <CargandoComponent texto="Cargando el sistema" />}
      </div>
    );
  }

  const errorCampo = {
    nombre: dato.nombre.trim().length < 2 ? 'Escriba el nombre del sistema.' : '',
    repositorio: validarRepositorio(dato.repositorio_url),
  };

  const guardar = async (evento) => {
    evento.preventDefault();
    setTocado(true);
    if (errorCampo.nombre || errorCampo.repositorio) return;
    setGuardando(true);
    setError('');
    try {
      const guardado = await sistemasApi.actualizar(id, { ...dato, rama: dato.rama.trim() || 'main' });
      const extra = guardado.revision ? ` Se volvió a leer el código: ${textoRevision(guardado.revision)}` : '';
      navegar(LISTADO, { state: { aviso: `Cambios de «${guardado.nombre}» guardados.${extra}` } });
    } catch (causa) {
      console.warn('No se pudo guardar el sistema', causa?.message);
      setError(causa?.message || 'No se pudo guardar el sistema.');
      setGuardando(false);
    }
  };

  const fuentes = sistema.fuentes ?? {};
  return (
    <div className="sistema">
      <EncabezadoDetalleComponent etiqueta="Editar sistema" titulo={sistema.nombre} auditoria={auditoriaSistema(sistema)}
        onVolver={() => navegar(LISTADO)} />
      <AvisoCodigoSistemaComponent sistema={sistema} />
      <SeccionesConPestanasComponent
        etiqueta="Secciones del sistema"
        inicial="datos"
        secciones={[
          {
            id: 'datos', titulo: 'Datos generales',
            contenido: (
              // Formulario solo de esta sección: las tablas tienen sus propios filtros y modales.
              <form id={FORMULARIO} onSubmit={guardar} noValidate aria-label="Datos generales del sistema">
                <FormularioSistemaComponent dato={dato} onCambiar={setDato} error={tocado ? errorCampo : {}}
                  bloqueado={!puedeDatos} nombreBloqueado={(sistema.hu?.total ?? 0) > 0}
                  nota={<p className="form-hint">Si cambia el repositorio o la rama, el código se vuelve a leer al guardar.</p>} />
              </form>
            ),
          },
          {
            id: 'glosario', titulo: 'Glosario', contador: (fuentes.glosario ?? []).length,
            contenido: (
              <TablaFuenteSistemaComponent sistemaId={sistema.id} tipo="glosario" lista={fuentes.glosario}
                editable={puedeFuentes} onCambio={recargar} />
            ),
          },
          {
            id: 'regla', titulo: 'Reglas', contador: (fuentes.regla ?? []).length,
            contenido: (
              <TablaFuenteSistemaComponent sistemaId={sistema.id} tipo="regla" lista={fuentes.regla}
                editable={puedeFuentes} onCambio={recargar} />
            ),
          },
        ]}
      />
      {error && <AlertaComponent type="danger" title="No se pudo guardar">{error}</AlertaComponent>}
      {guardando && <AlertaComponent type="info">Guardando… si cambió el repositorio, puede tardar hasta un minuto.</AlertaComponent>}
      <div className="mantenimiento__botones">
        <Link className="btn btn--outline btn--md" to={LISTADO}>Cancelar</Link>
        {puedeDatos && (
          <BotonComponent type="submit" form={FORMULARIO} disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar'}</BotonComponent>
        )}
      </div>
    </div>
  );
};
