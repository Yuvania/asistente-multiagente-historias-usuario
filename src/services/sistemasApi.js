import { request } from './analystApi.js';

// Sistemas que reciben historias de usuario y sus fuentes (glosario, reglas y mapa de módulos).
const base = '/sistemas';
const de = (id) => `${base}/${encodeURIComponent(id)}`;
const fuenteDe = (id, fuenteId) => `${de(id)}/fuentes/${encodeURIComponent(fuenteId)}`;

export const sistemasApi = Object.freeze({
  listar: ({ signal } = {}) => request(base, { signal }),
  listarActivo: ({ signal } = {}) => request(`${base}/activos`, { signal }),
  obtener: (id, { signal } = {}) => request(de(id), { signal }),
  registrar: (datos) => request(base, { method: 'POST', body: datos }),
  revisarCodigo: (id) => request(`${de(id)}/revisar-codigo`, { method: 'POST' }),
  crearFuente: (id, datos) => request(`${de(id)}/fuentes`, { method: 'POST', body: datos }),
  editarFuente: (id, fuenteId, datos) => request(fuenteDe(id, fuenteId), { method: 'PUT', body: datos }),
  eliminarFuente: (id, fuenteId) => request(fuenteDe(id, fuenteId), { method: 'DELETE' }),
});
