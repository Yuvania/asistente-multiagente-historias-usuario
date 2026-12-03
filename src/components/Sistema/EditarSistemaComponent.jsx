import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { PaginaDetalleComponent } from '../Comun/PaginaDetalleComponent';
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

  const errorCampo = !dato ? {} : {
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

  const fuentes = sistema?.fuentes ?? {};
  const listo = Boolean(sistema && dato);
  return (
    <PaginaDetalleComponent
      className="sistema"
      etiqueta="Editar sistema"
      titulo={sistema?.nombre ?? 'Sistema'}
      auditoria={sistema ? auditoriaSistema(sistema) : []}
      onVolver={() => navegar(LISTADO)}
      listo={listo}
      errorCarga={errorCarga}
      textoCargando="Cargando el sistema"
      antes={sistema && <AvisoCodigoSistemaComponent sistema={sistema} />}
      etiquetaSecciones="Secciones del sistema"
      secciones={listo ? [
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
      ] : []}
      pie={{
        formulario: FORMULARIO, volverA: LISTADO, guardando, puedeGuardar: puedeDatos, error,
        nota: guardando && <AlertaComponent type="info">Guardando… si cambió el repositorio, puede tardar hasta un minuto.</AlertaComponent>,
      }}
    />
  );
};
