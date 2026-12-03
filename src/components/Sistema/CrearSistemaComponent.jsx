import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ScanSearch } from 'lucide-react';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { EstadoVacioComponent } from '../Comun/EstadoVacioComponent';
import { EncabezadoDetalleComponent } from '../Comun/EncabezadoDetalleComponent';
import { SeccionesConPestanasComponent } from '../Comun/SeccionesComponent';
import { sistemasApi } from '../../services/sistemasApi';
import { validarRepositorio } from '../../utils/formatoSistema';
import { DATO_VACIO, FormularioSistemaComponent } from './DatosSistemaComponent';

const LISTADO = '/mantenimiento/sistemas';
const FORMULARIO = 'formulario-sistema-nuevo';

const PendienteDeCodigo = ({ nombre }) => (
  <EstadoVacioComponent
    icon={ScanSearch}
    title={`${nombre} se genera al guardar`}
    description="Al guardar se lee el código del repositorio (solo lectura) y se crean el glosario y las reglas. Después puede ajustarlos en Editar."
  />
);

// Sistemas › Crear: las mismas secciones que Editar y todo se guarda al presionar Guardar. El
// glosario y las reglas salen del código al guardar; el sistema queda activo de una vez y se revisa solo cada 15 días.
export const CrearSistemaComponent = () => {
  const navegar = useNavigate();
  const [dato, setDato] = useState(DATO_VACIO);
  const [tocado, setTocado] = useState(false);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState('');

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
      const sistema = await sistemasApi.registrar({ ...dato, rama: dato.rama.trim() || 'main' });
      navegar(`${LISTADO}/${sistema.id}`, { state: { revision: sistema.revision } });
    } catch (causa) {
      console.warn('No se pudo crear el sistema', causa?.message);
      setError(causa?.message || 'No se pudo crear el sistema.');
      setGuardando(false);
    }
  };

  return (
    <div className="sistema">
      <EncabezadoDetalleComponent etiqueta="Crear sistema" titulo={dato.nombre.trim() || 'Sistema nuevo'}
        onVolver={() => navegar(LISTADO)} />
      <SeccionesConPestanasComponent
        etiqueta="Secciones del sistema"
        inicial="datos"
        secciones={[
          {
            id: 'datos', titulo: 'Datos generales',
            contenido: (
              <form id={FORMULARIO} onSubmit={guardar} noValidate aria-label="Datos generales del sistema">
                <FormularioSistemaComponent dato={dato} onCambiar={setDato} error={tocado ? errorCampo : {}}
                  nota={<p className="form-hint">El sistema queda activo de una vez y aparece al crear una HU. Su código se vuelve a leer solo cada 15 días; lo que usted agregue o edite no se toca.</p>} />
              </form>
            ),
          },
          { id: 'glosario', titulo: 'Glosario', contenido: <PendienteDeCodigo nombre="El glosario" /> },
          { id: 'regla', titulo: 'Reglas', contenido: <PendienteDeCodigo nombre="Las reglas" /> },
        ]}
      />
      {error && <AlertaComponent type="danger" title="No se pudo crear el sistema">{error}</AlertaComponent>}
      {guardando && <AlertaComponent type="info">Leyendo el código del repositorio… puede tardar hasta un minuto.</AlertaComponent>}
      <div className="mantenimiento__botones">
        <Link className="btn btn--outline btn--md" to={LISTADO}>Cancelar</Link>
        <BotonComponent type="submit" form={FORMULARIO} disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar'}</BotonComponent>
      </div>
    </div>
  );
};
