// Ayudas comunes de las pruebas de punta a punta.
//
// La API se simula con page.route: no gasta cuota del modelo ni crea datos, y da el mismo resultado en Vite
// (npm run test:e2e) o en el contenedor (Docker). Contra la aplicación publicada (ambiente «Producción») solo
// corre la prueba rápida sin sesión (@publicas, e2e/publicas.spec.js): no inicia sesión, porque con Microsoft
// hay verificación en dos pasos, y no necesita usuarios de QA.
import { expect } from '@playwright/test';
import { ACCION } from '../../src/config/acciones.js';

// Hay un backend de verdad detrás (el contenedor o producción); con Vite solo está la interfaz.
export const HAY_BACKEND = Boolean(process.env.BASE_URL);
export const TOKEN_PRUEBA = 'token-sintetico-e2e';
export const CLAVE_PRUEBA = 'clave-sintetica';

export const TODAS_LAS_ACCIONES = Object.values(ACCION);

export const USUARIO_ADMINISTRADOR = Object.freeze({
  id: 'usuario-admin-e2e', usuario: 'admin.prueba', nombre: 'Administración de prueba', activo: true,
  roles: [{ id: 'rol-admin-e2e', nombre: 'Administrador' }], acciones: TODAS_LAS_ACCIONES,
});

export const USUARIO_CONSULTA = Object.freeze({
  id: 'usuario-consulta-e2e', usuario: 'consulta.prueba', nombre: 'Consulta de prueba', activo: true,
  roles: [{ id: 'rol-consulta-e2e', nombre: 'Consulta' }], acciones: [ACCION.HISTORIA_VER, ACCION.LECCION_VER],
});

const json = (route, cuerpo, status = 200) => route.fulfill({ status, json: cuerpo });

// La API de lectura vacía: así ninguna prueba depende de los datos del ambiente.
export async function simularApiVacia(page, { listaHistoria = [] } = {}) {
  await page.route('**/api/analista/historias', (route) => (
    route.request().method() === 'GET' ? json(route, listaHistoria) : json(route, {})));
  await page.route('**/api/analista/repositorio/historias', (route) => json(route, []));
  await page.route('**/api/analista/repositorio/cambios**', (route) => json(route, []));
  await page.route('**/api/analista/repositorio/lecciones**', (route) => json(route, []));
  await page.route('**/api/analista/pendientes', (route) => json(route, { por_decidir: [], avisos: [], total: 0 }));
  await page.route('**/api/analista/historias/*/documentos', (route) => json(route, DOCUMENTOS_VACIO));
  // El listado paginado: una sola página con las historias de la prueba.
  await page.route('**/api/analista/historias/pagina**', (route) => json(route, {
    registros: listaHistoria,
    paginaInfo: { paginaActual: 1, cantidadPorPagina: 10, cantidadPaginas: 1, total: listaHistoria.length },
    listaAnio: [],
  }));
}

// Documentos de una HU sin nada adjunto y con el almacenamiento configurado.
export const DOCUMENTOS_VACIO = Object.freeze({
  documentos: [], resumen: { firmada: false, firmada_en: null, adendas: 0 }, almacenamiento_configurado: true,
  tamano_maximo_mb: 10, formatos: [],
  categorias_leccion: ['Reglas de negocio', 'Datos requeridos', 'Validaciones', 'Excepciones', 'Comportamiento esperado'],
});

// Seguridad activa con un usuario. Antes de ingresar no hay sesión; con el token, la sesión es la del usuario.
export async function simularSesion(page, usuario = USUARIO_ADMINISTRADOR) {
  await page.route('**/api/analista/sesion', async (route) => {
    const request = route.request();
    if (request.method() === 'POST') {
      const { usuario: nombre, clave } = request.postDataJSON();
      if (nombre !== usuario.usuario || clave !== CLAVE_PRUEBA) {
        return json(route, { error: { code: 'SESION_REQUERIDA', message: 'Usuario o contraseña incorrectos.' } }, 401);
      }
      return json(route, { seguridad: true, usuario, token: TOKEN_PRUEBA });
    }
    const conToken = (request.headers().authorization || '') === `Bearer ${TOKEN_PRUEBA}`;
    return json(route, { seguridad: true, usuario: conToken ? usuario : null });
  });
  await page.route('**/api/analista/sesion/aprobadores', (route) => json(route, []));
  await page.route('**/api/analista/sesion/salir', (route) => json(route, { salida_url: null }));
}

export async function ingresar(page, nombre, clave) {
  const formulario = page.getByRole('form', { name: 'Iniciar sesión' });
  await expect(formulario).toBeVisible();
  await formulario.getByLabel('Usuario').fill(nombre);
  await formulario.getByLabel('Contraseña').fill(clave);
  await formulario.getByRole('button', { name: 'Ingresar' }).click();
}

// Ingresa como el usuario indicado, con la sesión simulada.
export async function ingresarComo(page, usuario = USUARIO_ADMINISTRADOR) {
  await simularApiVacia(page);
  await simularSesion(page, usuario);
  await page.goto('/', { waitUntil: 'domcontentloaded' });
  await ingresar(page, usuario.usuario, CLAVE_PRUEBA);
  await expect(page.getByRole('form', { name: 'Iniciar sesión' })).toBeHidden();
}

// Sin seguridad (como el desarrollo local): todo está permitido y no se pide ingresar.
export async function abrirSinSeguridad(page, ruta = '/', opciones = {}) {
  await simularApiVacia(page, opciones);
  await page.route('**/api/analista/sesion', (route) => json(route, { seguridad: false, usuario: null }));
  await page.goto(ruta, { waitUntil: 'domcontentloaded' });
}
