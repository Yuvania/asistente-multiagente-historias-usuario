import React from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { PaginaDetalleComponent } from '../Comun/PaginaDetalleComponent';
import { useSistema } from '../../hooks/useSistema';
import { textoRevision } from '../../utils/formatoSistema';
import { fechaCorta } from '../../utils/paginacionHistoria';
import { DatosGeneralesSistemaComponent } from './DatosSistemaComponent';
import { TablaFuenteSistemaComponent } from './TablaFuenteSistemaComponent';

const LISTADO = '/mantenimiento/sistemas';

// Avisos de la lectura del código: lo que encontró al crear el sistema o por qué no se pudo leer.
export const AvisoCodigoSistemaComponent = ({ sistema, revision }) => (
  <>
    {revision?.aviso && <AlertaComponent type="warning" title="Lectura del código">{revision.aviso}</AlertaComponent>}
    {revision && !revision.aviso && <AlertaComponent type="info" title="Código leído">{textoRevision(revision)}</AlertaComponent>}
    {sistema.aviso_codigo && !revision?.aviso && (
      <AlertaComponent type="warning" title="No se pudo leer el código">
        {sistema.aviso_codigo} Mientras tanto, el Asesor Técnico no revisa el impacto en el código y el glosario y las
        {' '}reglas no se actualizan. Se vuelve a intentar solo en la próxima revisión automática.
      </AlertaComponent>
    )}
  </>
);

export const auditoriaSistema = (sistema) => [
  { etiqueta: 'Creado por', valor: <>{sistema.creado_por || 'Sistema'} · <span className="codigo">{fechaCorta(sistema.creado_en)}</span></> },
];

// Sistemas › Ver (solo lectura): 1. Datos generales, 2. Glosario y 3. Reglas. Editar está en el
// listado (lápiz). Lo generado desde el código y lo que agregó una persona es lo que consultan los agentes.
export const DetalleSistemaComponent = () => {
  const { id } = useParams();
  const navegar = useNavigate();
  const ubicacion = useLocation();
  const { sistema, error } = useSistema(id);
  const fuentes = sistema?.fuentes ?? {};

  return (
    <PaginaDetalleComponent
      className="sistema"
      etiqueta="Sistema"
      titulo={sistema?.nombre ?? 'Sistema'}
      auditoria={sistema ? auditoriaSistema(sistema) : []}
      onVolver={() => navegar(LISTADO)}
      listo={Boolean(sistema)}
      errorCarga={error}
      textoCargando="Cargando el sistema"
      antes={sistema && <AvisoCodigoSistemaComponent sistema={sistema} revision={ubicacion.state?.revision} />}
      etiquetaSecciones="Secciones del sistema"
      secciones={sistema ? [
        { id: 'datos', titulo: 'Datos generales', contenido: <DatosGeneralesSistemaComponent sistema={sistema} /> },
        {
          id: 'glosario', titulo: 'Glosario', contador: (fuentes.glosario ?? []).length,
          contenido: <TablaFuenteSistemaComponent sistemaId={sistema.id} tipo="glosario" lista={fuentes.glosario} />,
        },
        {
          id: 'regla', titulo: 'Reglas', contador: (fuentes.regla ?? []).length,
          contenido: <TablaFuenteSistemaComponent sistemaId={sistema.id} tipo="regla" lista={fuentes.regla} />,
        },
      ] : []}
    />
  );
};
