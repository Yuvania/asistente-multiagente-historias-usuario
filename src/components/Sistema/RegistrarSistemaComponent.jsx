import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { TituloPaginaComponent } from '../Comun/TituloPaginaComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { AreaTextoComponent } from '../Comun/AreaTextoComponent';
import { TarjetaComponent } from '../Comun/TarjetaComponent';
import { sistemasApi } from '../../services/sistemasApi';
import { validarRepositorio } from '../../utils/formatoSistema';

// Registrar un sistema: al guardar se lee su código y se proponen las fuentes para que el Product Owner las apruebe.
const listaPaso = [
  ['Se lee el código', 'Se descarga una copia de solo lectura del repositorio: nunca se ejecuta ni se modifica.'],
  ['Se proponen las fuentes', 'Glosario, reglas vigentes con su archivo y mapa de módulos, a partir del código.'],
  ['El Product Owner revisa y aprueba', 'Cada propuesta se aprueba, se edita o se descarta. Nada entra sin aprobación.'],
  ['El sistema queda disponible', 'Al publicarlo aparece al crear una HU. Si el código cambia, se avisa en esta pantalla.'],
];

export const RegistrarSistemaComponent = () => {
  const navegar = useNavigate();
  const [dato, setDato] = useState({ nombre: '', descripcion: '', repositorio_url: '', rama: 'main' });
  const [tocado, setTocado] = useState(false);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState('');

  const errorNombre = dato.nombre.trim().length < 2 ? 'Escriba el nombre del sistema.' : '';
  const errorRepositorio = validarRepositorio(dato.repositorio_url);
  const cambiar = (campo) => (evento) => setDato((actual) => ({ ...actual, [campo]: evento.target.value }));

  const guardar = async (evento) => {
    evento.preventDefault();
    setTocado(true);
    if (errorNombre || errorRepositorio) return;
    setGuardando(true);
    setError('');
    try {
      const sistema = await sistemasApi.registrar({ ...dato, rama: dato.rama.trim() || 'main' });
      navegar(`/mantenimiento/sistemas/${sistema.id}`, { state: { revision: sistema.revision } });
    } catch (causa) {
      console.warn('No se pudo registrar el sistema', causa?.message);
      setError(causa?.message || 'No se pudo registrar el sistema.');
      setGuardando(false);
    }
  };

  return (
    <div className="sistema">
      <TituloPaginaComponent
        title="Registrar sistema"
        description="Indique el sistema y su repositorio. Se leerá el código para proponer el glosario, las reglas y el mapa de módulos."
      />
      <div className="sistema__columnas">
        <form className="sistema__formulario" onSubmit={guardar} noValidate>
          <TarjetaComponent title="Datos del sistema">
            <CampoTextoComponent id="sistema-nombre" label="Nombre del sistema" required maxLength={120}
              value={dato.nombre} onChange={cambiar('nombre')} error={tocado ? errorNombre : ''} />
            <AreaTextoComponent id="sistema-descripcion" label="Descripción" rows={2} maxLength={500}
              value={dato.descripcion} onChange={cambiar('descripcion')} hint="Qué hace el sistema, en una frase." />
          </TarjetaComponent>
          <TarjetaComponent title="Código fuente">
            <div className="sistema__fila">
              <CampoTextoComponent id="sistema-repositorio" label="Repositorio" required maxLength={300}
                className="sistema__codigo" value={dato.repositorio_url} onChange={cambiar('repositorio_url')}
                placeholder="https://dev.azure.com/organizacion/proyecto/_git/sistema"
                hint="Azure DevOps o GitHub, con https y sin claves en la dirección."
                error={tocado ? errorRepositorio : ''} />
              <CampoTextoComponent id="sistema-rama" label="Rama" maxLength={100} className="sistema__codigo"
                value={dato.rama} onChange={cambiar('rama')} />
            </div>
          </TarjetaComponent>
          {error && <AlertaComponent type="danger" title="No se pudo registrar el sistema">{error}</AlertaComponent>}
          {guardando && <AlertaComponent type="info">Leyendo el código del repositorio… puede tardar hasta un minuto.</AlertaComponent>}
          <div className="mantenimiento__botones">
            <Link className="btn btn--outline btn--md" to="/mantenimiento/sistemas">Cancelar</Link>
            <BotonComponent type="submit" disabled={guardando}>{guardando ? 'Registrando…' : 'Registrar y proponer fuentes'}</BotonComponent>
          </div>
        </form>
        <TarjetaComponent title="Qué pasa después" className="sistema__pasos">
          <ol className="sistema__lista-paso">
            {listaPaso.map(([titulo, texto]) => (
              <li key={titulo}><strong>{titulo}</strong><span>{texto}</span></li>
            ))}
          </ol>
          <p className="form-hint">
            Los estándares de interfaz, de código y el checklist son de la organización: valen para todos los sistemas.
          </p>
        </TarjetaComponent>
      </div>
    </div>
  );
};
