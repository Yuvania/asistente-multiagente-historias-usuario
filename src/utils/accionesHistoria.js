import { estaFirmada } from './documentosHu';

// Qué acciones tiene cada HU según su estado. Un solo lugar para el listado y el detalle.
// Descargar ya no está aquí: una HU puede tener varios archivos y se descargan desde Detalle › Documentos.
export const ACCION = Object.freeze({
  VER: 'ver',
  EDITAR: 'editar',
  SOLICITAR_CAMBIO: 'solicitar-cambio',
  ELIMINAR: 'eliminar',
});

export function accionesDisponibles(story = {}, { omitir = [] } = {}) {
  // Una HU firmada queda cerrada: solo se consulta (desde su detalle se crea una HU nueva o se adjunta una adenda).
  if (estaFirmada(story)) return [ACCION.VER].filter((accion) => !omitir.includes(accion));
  const acciones = [ACCION.VER, ACCION.EDITAR];
  // Solo una HU aprobada pasa por Solicitar cambio: antes de aprobarse se edita directamente.
  if (story.status === 'aprobada') acciones.push(ACCION.SOLICITAR_CAMBIO);
  acciones.push(ACCION.ELIMINAR);
  return acciones.filter((accion) => !omitir.includes(accion));
}
