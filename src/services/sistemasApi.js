import { request } from './analystApi.js';

// Sistemas que reciben historias de usuario y sus fuentes (glosario, reglas y mapa de módulos).
const base = '/sistemas';
const de = (id) => `${base}/${encodeURIComponent(id)}`;

export const sistemasApi = Object.freeze({
  listar: ({ signal } = {}) => request(base, { signal }),
  listarActivo: ({ signal } = {}) => request(`${base}/activos`, { signal }),
  obtener: (id, { signal } = {}) => request(de(id), { signal }),
  registrar: (datos) => request(base, { method: 'POST', body: datos }),
  revisarCodigo: (id) => request(`${de(id)}/revisar-codigo`, { method: 'POST' }),
  decidir: (id, fuenteId, datos) => request(`${de(id)}/fuentes/${encodeURIComponent(fuenteId)}`, { method: 'PATCH', body: datos }),
  publicar: (id) => request(`${de(id)}/publicar`, { method: 'POST' }),
});
