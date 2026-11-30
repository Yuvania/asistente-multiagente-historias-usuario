import { expect, test } from './soporte/prueba.js';
import { HAY_BACKEND } from './soporte/ambiente.js';

// Prueba rápida sin sesión: la única que corre contra la aplicación publicada (ambiente «Producción»).
// No inicia sesión (con Microsoft hay verificación en dos pasos), no crea ni cambia datos y no usa usuarios
// de QA. Con Vite (sin backend) la sesión se simula; contra el contenedor o producción no se simula nada.
test.describe('Prueba rápida sin sesión', { tag: '@publicas' }, () => {
  test('el servicio responde y dice cómo se inicia sesión', async ({ request }) => {
    test.skip(!HAY_BACKEND, 'Con Vite no hay backend.');
    expect((await request.get('/healthz')).ok()).toBeTruthy();
    const sesion = await request.get('/api/analista/sesion');
    expect(sesion.ok()).toBeTruthy();
    const cuerpo = await sesion.json();
    expect(typeof cuerpo.seguridad).toBe('boolean');
    expect(['local', 'entra']).toContain(cuerpo.autenticacion);
  });

  test('sin sesión la API no entrega historias', async ({ request }) => {
    test.skip(!HAY_BACKEND, 'Con Vite no hay backend.');
    const { seguridad } = await (await request.get('/api/analista/sesion')).json();
    test.skip(!seguridad, 'Este ambiente no tiene la seguridad activa.');
    expect((await request.get('/api/analista/historias')).status()).toBe(401);
  });

  test('la pantalla de ingreso abre', async ({ page, request }) => {
    if (HAY_BACKEND) {
      const { seguridad } = await (await request.get('/api/analista/sesion')).json();
      test.skip(!seguridad, 'Este ambiente no tiene la seguridad activa: no pide ingresar.');
    } else {
      await page.route('**/api/analista/sesion', (route) => route.fulfill({
        status: 200, json: { seguridad: true, usuario: null, autenticacion: 'entra' },
      }));
    }
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    await expect(page.getByRole('heading', { name: 'Ingresar' })).toBeVisible();
    const microsoft = page.getByRole('button', { name: 'Iniciar sesión con Microsoft' });
    const formulario = page.getByRole('form', { name: 'Iniciar sesión' });
    await expect(microsoft.or(formulario)).toBeVisible();
  });
});
