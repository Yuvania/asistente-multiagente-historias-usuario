// Códigos de error del backend que la interfaz trata de forma especial (fuera de los servicios, para que las
// pruebas que simulan un servicio no tengan que repetirlos).

// El filtro de seguridad de Azure bloqueó el texto: hay que corregirlo; reintentar o el modo manual no sirven.
export const CODIGO_CONTENIDO_BLOQUEADO = 'CONTENIDO_BLOQUEADO';
