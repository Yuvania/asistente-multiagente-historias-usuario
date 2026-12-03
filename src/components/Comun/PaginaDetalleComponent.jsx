import React from 'react';
import { Link } from 'react-router-dom';
import { AlertaComponent } from './AlertaComponent';
import { BotonComponent } from './BotonComponent';
import { CargandoComponent } from './CargandoComponent';
import { EncabezadoDetalleComponent } from './EncabezadoDetalleComponent';
import { SeccionesConPestanasComponent } from './SeccionesComponent';

// Pantalla estándar de Ver, Editar y Crear: encabezado, «Cargando» o error mientras no hay registro, avisos (antes),
// las secciones («1. Datos generales» primero) y, en Editar y Crear, el pie con Cancelar y Guardar.
// - listo: ya está el registro (en Crear, siempre). errorCarga: por qué no se pudo cargar.
// - pie: { formulario, volverA, guardando, puedeGuardar, error, nota } — Guardar envía el <form id={formulario}>
//   de la sección Datos generales (sin formularios anidados).
export const PaginaDetalleComponent = ({
  etiqueta, titulo, codigo = false, auditoria = [], onVolver, listo = true, errorCarga = '', textoCargando = 'Cargando',
  antes = null, secciones = [], etiquetaSecciones = 'Secciones', inicial = 'datos', pie = null, className = '',
}) => (
  <div className={`pagina-detalle${className ? ` ${className}` : ''}`}>
    <EncabezadoDetalleComponent etiqueta={etiqueta} titulo={titulo} codigo={codigo} auditoria={listo ? auditoria : []}
      onVolver={onVolver} />
    {!listo ? (
      errorCarga
        ? <AlertaComponent type="danger" title="No se pudo cargar">{errorCarga}</AlertaComponent>
        : <CargandoComponent texto={textoCargando} />
    ) : (
      <>
        {antes}
        <SeccionesConPestanasComponent etiqueta={etiquetaSecciones} inicial={inicial} secciones={secciones} />
        {pie && <PieFormularioComponent {...pie} />}
      </>
    )}
  </div>
);

export const PieFormularioComponent = ({ formulario, volverA, guardando = false, puedeGuardar = true, error = '', nota = null }) => (
  <>
    {error && <AlertaComponent type="danger" title="No se pudo guardar">{error}</AlertaComponent>}
    {nota}
    <div className="pie-formulario">
      <Link className="btn btn--outline btn--md" to={volverA}>Cancelar</Link>
      {puedeGuardar && (
        <BotonComponent type="submit" form={formulario} disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar'}</BotonComponent>
      )}
    </div>
  </>
);
