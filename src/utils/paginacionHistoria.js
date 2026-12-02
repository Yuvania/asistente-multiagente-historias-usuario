import { estadoVisible, tieneAdenda } from './documentosHu';

// Filtros del listado de historias. El servidor aplica los mismos (agentes/historias/paginacion.py); este archivo
// los usa sin backend (pruebas, desarrollo local) sobre la caché del navegador.
export const FILTRO_HISTORIA_VACIO = Object.freeze({ codigo: '', titulo: '', estado: '', sistema: '', anio: '' });

export const OPCION_ESTADO_HISTORIA = Object.freeze([
  { value: '', label: 'Todos' },
  { value: 'borrador', label: 'Borrador' },
  { value: 'en_analisis', label: 'En análisis' },
  { value: 'pendiente_de_informacion', label: 'Pendiente de información' },
  { value: 'generada', label: 'Generada' },
  { value: 'revisada', label: 'Revisada' },
  { value: 'aprobada', label: 'Aprobada (sin firmar)' },
  { value: 'firmada', label: 'Firmada' },
  { value: 'con_adenda', label: 'Con adenda' },
]);

export const normalizarTexto = (texto) => String(texto ?? '')
  .normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().split(/\s+/).filter(Boolean).join(' ');

const anioDe = (historia) => {
  const texto = String(historia?.createdAt ?? '').slice(0, 4);
  return /^\d{4}$/.test(texto) ? Number(texto) : null;
};

export function listaAnio(lista = []) {
  return [...new Set(lista.map(anioDe).filter(Boolean))].sort((a, b) => b - a);
}

export function filtrarHistoria(lista = [], filtro = FILTRO_HISTORIA_VACIO) {
  const contiene = (valor, buscado) => normalizarTexto(valor).includes(normalizarTexto(buscado));
  return lista.filter((historia) => {
    if (filtro.codigo && !contiene(historia.number, filtro.codigo)) return false;
    if (filtro.titulo && !contiene(historia.title, filtro.titulo)) return false;
    if (filtro.sistema && normalizarTexto(historia.system) !== normalizarTexto(filtro.sistema)) return false;
    if (filtro.anio && anioDe(historia) !== Number(filtro.anio)) return false;
    if (filtro.estado === 'con_adenda') return tieneAdenda(historia);
    if (filtro.estado) return estadoVisible(historia) === filtro.estado;
    return true;
  });
}

// «2026-11-30» → «30/11/2026». Si no es una fecha ISO, se deja como viene.
export function fechaCorta(valor) {
  const coincidencia = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(valor ?? ''));
  return coincidencia ? `${coincidencia[3]}/${coincidencia[2]}/${coincidencia[1]}` : String(valor ?? '');
}
