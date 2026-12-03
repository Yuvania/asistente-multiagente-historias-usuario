// A dónde se vuelve para retomar un flujo guardado (lista «En proceso», Notificaciones y Solicitar cambio).
// - Una HU nueva: el asistente, en el paso donde quedó.
// - Una solicitud de cambio, hasta la decisión: la pantalla Solicitar cambio de su HU aprobada.
// - Una solicitud de cambio aceptada como cambio de alcance (nuevo análisis, preguntas, aprobación): el asistente,
//   como revisión de esa HU.
const ETAPA_SOLICITUD = new Set(['gestor_cambios', 'decision_humana', 'aplicar_decision']);

export const esSolicitudCambio = (flujo) => flujo?.modo === 'post_grooming' && Boolean(flujo?.historia_id);

export const rutaRetomar = (flujo) => {
  const id = encodeURIComponent(flujo.workflow_id);
  if (!esSolicitudCambio(flujo)) return `/historias/nueva?flujo=${id}`;
  const hu = encodeURIComponent(flujo.historia_id);
  return ETAPA_SOLICITUD.has(flujo.etapa)
    ? `/historias/${hu}/solicitar-cambio`
    : `/historias/nueva?flujo=${id}&revision=${hu}`;
};
