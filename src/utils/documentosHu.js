// Documentos de una HU: la HU firmada, sus adendas y otros documentos (las reglas las valida el servidor).
// Una HU aprobada pasa a «Firmada» (su último estado) cuando se adjunta su documento firmado; desde ahí queda cerrada
// a revisiones: si cambia la funcionalidad se crea una HU nueva y si el cambio es solo de forma se adjunta una adenda,
// y la HU sigue firmada. «Otro» (minuta, correo, anexo) se adjunta en cualquier estado y no cambia nada.

export const TIPO_DOCUMENTO = Object.freeze({ firmada: 'HU firmada', adenda: 'Adenda', otro: 'Otro' });
export const OPCION_TIPO_DOCUMENTO = Object.freeze(
  Object.entries(TIPO_DOCUMENTO).map(([value, label]) => ({ value, label })),
);
export const EXTENSION_PERMITIDA = Object.freeze(['.pdf', '.docx', '.xlsx']);
export const ACEPTA_ARCHIVO = EXTENSION_PERMITIDA.join(',');
export const TAMANO_MAXIMO_MB = 10;
export const CATEGORIA_LECCION = Object.freeze([
  'Reglas de negocio', 'Datos requeridos', 'Validaciones', 'Excepciones', 'Comportamiento esperado',
]);

// El servidor agrega a cada historia { firmada, firmada_en, adendas, otros }; una historia vieja puede no traerlo.
export const resumenDocumentos = (story) => ({
  firmada: Boolean(story?.documentos?.firmada),
  firmadaEn: story?.documentos?.firmada_en ?? null,
  adendas: Number(story?.documentos?.adendas) || 0,
  otros: Number(story?.documentos?.otros) || 0,
});

export const estaFirmada = (story) => resumenDocumentos(story).firmada;
export const tieneAdenda = (story) => resumenDocumentos(story).adendas > 0;
export const tieneOtro = (story) => resumenDocumentos(story).otros > 0;

// El estado que se muestra: «firmada» en lugar de «aprobada» cuando ya tiene su documento firmado.
export const estadoVisible = (story) => (estaFirmada(story) ? 'firmada' : story?.status);

const extensionDe = (nombre = '') => {
  const punto = nombre.lastIndexOf('.');
  return punto >= 0 ? nombre.slice(punto).toLowerCase() : '';
};

// Revisión rápida antes de enviar (el servidor revisa también el contenido real del archivo).
export function validarArchivo(archivo, maximoMb = TAMANO_MAXIMO_MB) {
  if (!archivo) return 'Elija un archivo.';
  const extension = extensionDe(archivo.name);
  if (['.docm', '.xlsm'].includes(extension)) return 'No se aceptan archivos con macros. Guárdelo como .docx o .xlsx.';
  if (['.doc', '.xls'].includes(extension)) return 'Ese formato es antiguo. Guárdelo como .docx o .xlsx.';
  if (!EXTENSION_PERMITIDA.includes(extension)) return 'Solo se aceptan archivos PDF, Word (.docx) o Excel (.xlsx).';
  if (archivo.size === 0) return 'El archivo está vacío.';
  if (archivo.size > maximoMb * 1024 * 1024) return `El archivo pesa más de ${maximoMb} MB.`;
  return '';
}

// La adenda exige el motivo y la lección aprendida (por qué fue necesaria), para que esa información no se pierda.
export function validarAdenda({ motivo = '', leccion = '', categoria = '' } = {}) {
  const error = {};
  if (motivo.trim().length < 10) error.motivo = 'Explique qué cambia la adenda (al menos 10 caracteres).';
  if (leccion.trim().length < 10) error.leccion = 'La lección aprendida es obligatoria (al menos 10 caracteres).';
  if (!CATEGORIA_LECCION.includes(categoria)) error.categoria = 'Elija la categoría de la lección.';
  return error;
}

export function formatoTamano(bytes = 0) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1).replace('.', ',')} MB`;
}

export function formatoFecha(valor) {
  if (!valor) return '';
  const fecha = new Date(valor);
  if (Number.isNaN(fecha.getTime())) return String(valor);
  return fecha.toLocaleString('es-CR', { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' });
}
