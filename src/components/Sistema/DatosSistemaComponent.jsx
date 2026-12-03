import React from 'react';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { AreaTextoComponent } from '../Comun/AreaTextoComponent';
import { TarjetaComponent } from '../Comun/TarjetaComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { estadoSistema, textoFuente, textoHu, textoRevisionAutomatica } from '../../utils/formatoSistema';

export const DATO_VACIO = Object.freeze({ nombre: '', descripcion: '', repositorio_url: '', rama: 'main' });

// «1. Datos generales» en Ver: campos de solo lectura.
export const DatosGeneralesSistemaComponent = ({ sistema }) => (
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
      <div className="detalle-datos__campo">
        <dt>Historias de usuario</dt>
        <dd>{textoHu(sistema.hu)}</dd>
      </div>
      <div className="detalle-datos__campo detalle-datos__campo--ancho">
        <dt>Descripción</dt>
        <dd>{sistema.descripcion || '—'}</dd>
      </div>
      <div className="detalle-datos__campo detalle-datos__campo--ancho">
        <dt>Repositorio de código</dt>
        <dd><span className="sistema__codigo">{sistema.repositorio_url}</span> · rama {sistema.rama || 'main'}</dd>
      </div>
      <div className="detalle-datos__campo detalle-datos__campo--ancho">
        <dt>Revisión automática del código</dt>
        <dd>{textoRevisionAutomatica(sistema)}</dd>
      </div>
    </dl>
  </section>
);

// «1. Datos generales» en Crear y Editar: el formulario. El nombre no cambia si el sistema ya tiene HU
// (las HU guardan el sistema por su nombre).
export const FormularioSistemaComponent = ({
  dato, onCambiar, error = {}, bloqueado = false, nombreBloqueado = false, nota = null,
}) => {
  const cambiar = (campo) => (evento) => onCambiar({ ...dato, [campo]: evento.target.value });
  return (
    <TarjetaComponent title="Datos generales">
      <CampoTextoComponent id="sistema-nombre" label="Nombre del sistema" required maxLength={120}
        value={dato.nombre} onChange={cambiar('nombre')} error={error.nombre} disabled={bloqueado || nombreBloqueado}
        hint={nombreBloqueado ? 'No se cambia porque el sistema ya tiene historias de usuario.' : undefined} />
      <AreaTextoComponent id="sistema-descripcion" label="Descripción" rows={2} maxLength={500}
        value={dato.descripcion} onChange={cambiar('descripcion')} hint="Qué hace el sistema, en una frase." disabled={bloqueado} />
      <div className="sistema__fila">
        <CampoTextoComponent id="sistema-repositorio" label="Repositorio" required maxLength={300}
          className="sistema__codigo" value={dato.repositorio_url} onChange={cambiar('repositorio_url')}
          placeholder="https://dev.azure.com/organizacion/proyecto/_git/sistema"
          hint="Azure DevOps o GitHub, con https y sin claves en la dirección." error={error.repositorio} disabled={bloqueado} />
        <CampoTextoComponent id="sistema-rama" label="Rama" maxLength={100} className="sistema__codigo"
          value={dato.rama} onChange={cambiar('rama')} disabled={bloqueado} />
      </div>
      {nota}
    </TarjetaComponent>
  );
};
