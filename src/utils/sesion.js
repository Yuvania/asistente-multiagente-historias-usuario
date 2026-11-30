// Sesión por usuario. Con usuario y contraseña locales, el token se guarda en este navegador y viaja en cada
// llamada a la API. Con Microsoft (Entra ID) no hay token aquí: la sesión va en una cookie HttpOnly que el
// navegador envía solo y que JavaScript no puede leer.
export const TOKEN_SESION_KEY = 'historias_sesion_token';
export const EVENTO_SESION_VENCIDA = 'historias-usuario:sesion-vencida';
// Con la cookie, el servidor exige este encabezado en lo que cambia datos: otro sitio no puede ponerlo (CSRF).
export const ENCABEZADO_SOLICITUD = 'X-Historias-Solicitud';
let haySesion = false;

export function marcarSesionActiva(activa) {
  haySesion = Boolean(activa);
}

export function leerToken() {
  try {
    return localStorage.getItem(TOKEN_SESION_KEY) || '';
  } catch (error) {
    console.error('No se pudo leer la sesión:', error);
    return '';
  }
}

export function guardarToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_SESION_KEY, token);
    else localStorage.removeItem(TOKEN_SESION_KEY);
  } catch (error) {
    console.error('No se pudo guardar la sesión:', error);
  }
}

export function encabezadoSesion() {
  const token = leerToken();
  return token ? { Authorization: `Bearer ${token}`, [ENCABEZADO_SOLICITUD]: '1' } : { [ENCABEZADO_SOLICITUD]: '1' };
}

// La API respondió 401: la sesión venció o el usuario se desactivó. La interfaz vuelve a pedir el ingreso.
export function avisarSesionVencida(status) {
  if (status === 401 && (leerToken() || haySesion)) window.dispatchEvent(new Event(EVENTO_SESION_VENCIDA));
}
