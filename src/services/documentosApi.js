import { AnalystApiError, request } from './analystApi.js';
import { avisarSesionVencida, encabezadoSesion } from '../utils/sesion.js';

const API_BASE = '/api/analista';
const ruta = (historiaId) => `/historias/${encodeURIComponent(historiaId)}/documentos`;

// El archivo va siempre por el backend (valida la sesión y la acción); el navegador no habla con el almacenamiento.
async function enviar(path, { method, body }) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method, body, headers: { Accept: '*/*', ...encabezadoSesion() }, credentials: 'same-origin', cache: 'no-store',
    });
  } catch (cause) {
    const error = new AnalystApiError(0);
    error.cause = cause;
    error.code = 'NETWORK_ERROR';
    error.retryable = true;
    throw error;
  }
  avisarSesionVencida(response.status);
  if (!response.ok) {
    let payload = {};
    try {
      payload = await response.json();
    } catch {
      payload = {};
    }
    throw new AnalystApiError(response.status, payload);
  }
  return response;
}

export const documentosApi = Object.freeze({
  listar: (historiaId, { signal } = {}) => request(ruta(historiaId), { signal }),
  subir: async (historiaId, { archivo, tipo, motivo = '', leccion = '', categoria = '', descripcion = '' }) => {
    const datos = new FormData();
    datos.append('archivo', archivo, archivo.name);
    datos.append('tipo', tipo);
    if (tipo === 'adenda') {
      datos.append('motivo', motivo);
      datos.append('leccion', leccion);
      datos.append('categoria', categoria);
    }
    if (tipo === 'otro' && descripcion) datos.append('descripcion', descripcion);
    const response = await enviar(ruta(historiaId), { method: 'POST', body: datos });
    return response.json();
  },
  eliminar: (historiaId, documentoId) => request(`${ruta(historiaId)}/${encodeURIComponent(documentoId)}`, { method: 'DELETE' }),
  // Trae el archivo con la sesión y lo guarda con su nombre original.
  descargar: async (historiaId, documento) => {
    const response = await enviar(`${ruta(historiaId)}/${encodeURIComponent(documento.id)}/archivo`, { method: 'GET' });
    const contenido = await response.blob();
    const url = URL.createObjectURL(contenido);
    const enlace = document.createElement('a');
    enlace.href = url;
    enlace.download = documento.nombre;
    document.body.appendChild(enlace);
    enlace.click();
    enlace.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
});
