import { expect, test } from './soporte/prueba.js';
import { USUARIO_ADMINISTRADOR, ingresarComo } from './soporte/ambiente.js';

// Menú de 2 niveles como máximo: Mantenimiento › Pruebas automatizadas. Los grupos (Seguridad y Mantenimiento)
// muestran sus opciones directamente, sin títulos de sección.
// En web se despliega en la barra lateral, en tablet abre un panel y en móvil va dentro de «Más».
test.describe('Menú principal', { tag: '@inicio-sesion' }, () => {
  test('llega a Pruebas automatizadas por Mantenimiento', async ({ page }, testInfo) => {
    await ingresarComo(page, USUARIO_ADMINISTRADOR);
    await page.route('**/api/analista/pruebas/**', (route) => route.fulfill({ status: 200, json: {
      configurado: false, faltante: ['GITHUB_PRUEBAS_TOKEN'], lista_menu: [], lista_alcance: [], lista_ambiente: [], lista_navegador: [],
      indicador: { ultima: null, tasa_exito: null }, activa: null, lista_ejecucion: [],
    } }));
    const movil = testInfo.project.name === 'movil';

    await test.step(movil ? 'Abre «Más»' : 'Abre Mantenimiento', async () => {
      if (movil) {
        await page.getByRole('button', { name: 'Más opciones' }).click();
      } else {
        const grupo = page.getByRole('button', { name: 'Mantenimiento' });
        await grupo.click();
        await expect(grupo).toHaveAttribute('aria-expanded', 'true');
      }
    });

    await test.step('Ve las opciones de Mantenimiento, sin las de Seguridad', async () => {
      const contenedor = movil ? page.getByRole('dialog', { name: 'Más opciones' }) : page.getByRole('navigation', { name: 'Menú principal' });
      const mantenimiento = contenedor.getByRole('group', { name: 'Mantenimiento' });
      await expect(mantenimiento.getByRole('link')).toHaveText(['Sistemas', 'Pruebas automatizadas', 'Consumo del modelo', 'Observabilidad']);
      await expect(mantenimiento.getByRole('link', { name: 'Usuarios' })).toHaveCount(0);
      await mantenimiento.getByRole('link', { name: 'Pruebas automatizadas' }).click();
    });

    await test.step('Abre la pantalla y la ruta dice dónde está', async () => {
      await expect(page).toHaveURL(/\/mantenimiento\/pruebas$/);
      await expect(page.getByRole('heading', { level: 1, name: 'Pruebas automatizadas' })).toBeVisible();
      await expect(page.getByRole('navigation', { name: 'Está en' })).toHaveText(/^\s*Mantenimiento\s*›\s*Pruebas automatizadas\s*$/);
    });
  });

  test('llega a Roles y acciones por Seguridad', async ({ page }, testInfo) => {
    await ingresarComo(page, USUARIO_ADMINISTRADOR);
    await page.route('**/api/analista/mantenimiento/**', (route) => route.fulfill({ status: 200, json: [] }));
    const movil = testInfo.project.name === 'movil';
    if (movil) {
      await page.getByRole('button', { name: 'Más opciones' }).click();
    } else {
      await page.getByRole('button', { name: 'Seguridad' }).click();
    }
    const contenedor = movil ? page.getByRole('dialog', { name: 'Más opciones' }) : page.getByRole('navigation', { name: 'Menú principal' });
    const seguridad = contenedor.getByRole('group', { name: 'Seguridad' });
    await expect(seguridad.getByRole('link')).toHaveText(['Usuarios', 'Roles y acciones', 'Bitácora de seguridad']);
    await seguridad.getByRole('link', { name: 'Roles y acciones' }).click();
    await expect(page).toHaveURL(/\/seguridad\/roles$/);
    await expect(page.getByRole('navigation', { name: 'Está en' })).toHaveText(/^\s*Seguridad\s*›\s*Roles y acciones\s*$/);
  });

  test('las direcciones viejas llevan a las nuevas', async ({ page }) => {
    await ingresarComo(page, USUARIO_ADMINISTRADOR);
    await page.goto('/pendientes', { waitUntil: 'domcontentloaded' });
    await expect(page).toHaveURL(/\/notificaciones$/);
    await page.goto('/mantenimiento', { waitUntil: 'domcontentloaded' });
    await expect(page).toHaveURL(/\/mantenimiento\/pruebas$/);
    await page.goto('/mantenimiento/roles', { waitUntil: 'domcontentloaded' });
    await expect(page).toHaveURL(/\/seguridad\/roles$/);
  });
});
