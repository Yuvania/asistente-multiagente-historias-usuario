import { expect, test } from './soporte/prueba.js';
import { USUARIO_ADMINISTRADOR, ingresarComo } from './soporte/ambiente.js';

const LISTA_ACCION = [
  { codigo: 'historia.ver', nombre: 'Acceder a Historias de usuario', modulo: 'Historias de usuario' },
  { codigo: 'historia.crear', nombre: 'Crear historia', modulo: 'Historias de usuario' },
  { codigo: 'historia.aprobar', nombre: 'Aprobar historia', modulo: 'Historias de usuario' },
  { codigo: 'prueba.ejecutar', nombre: 'Ejecutar pruebas automatizadas', modulo: 'Pruebas automatizadas' },
];
const LISTA_ROL = [
  { id: 'rol-po', nombre: 'Product Owner', descripcion: 'Aprueba historias.', acciones: ['historia.ver', 'historia.aprobar'], usuarios: 1 },
  { id: 'rol-analista', nombre: 'Analista de negocio', descripcion: 'Crea historias.', acciones: ['historia.ver', 'historia.crear'], usuarios: 1 },
];
const LISTA_USUARIO = [
  { id: 'u-po', usuario: 'po.prueba', nombre: 'Product Owner de prueba', activo: true, roles: [{ id: 'rol-po', nombre: 'Product Owner' }] },
  { id: 'u-an', usuario: 'analista.prueba', nombre: 'Analista de prueba', activo: false, roles: [{ id: 'rol-analista', nombre: 'Analista de negocio' }] },
];

// Seguridad: usuarios con sus roles y roles con sus acciones (con nombres legibles, nunca códigos).
test.describe('Seguridad', { tag: '@seguridad' }, () => {
  test.beforeEach(async ({ page }) => {
    await ingresarComo(page, USUARIO_ADMINISTRADOR);
    await page.route('**/api/analista/mantenimiento/acciones', (route) => route.fulfill({ status: 200, json: LISTA_ACCION }));
    await page.route('**/api/analista/mantenimiento/roles', (route) => route.fulfill({ status: 200, json: LISTA_ROL }));
    await page.route('**/api/analista/mantenimiento/usuarios**', (route) => route.fulfill({ status: 200, json: LISTA_USUARIO }));
  });

  test('lista los usuarios con sus roles', { tag: '@usuarios' }, async ({ page }) => {
    await page.goto('/seguridad/usuarios', { waitUntil: 'domcontentloaded' });
    await expect(page.getByRole('heading', { level: 1, name: 'Usuarios' })).toBeVisible();
    const tabla = page.getByRole('table');
    await expect(tabla.getByText('Product Owner de prueba')).toBeVisible();
    await expect(tabla.getByText('analista.prueba')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Crear' })).toBeVisible();
  });

  test('editar un usuario abre su propia pantalla, sin el listado, y Atrás vuelve al listado', { tag: '@usuarios' }, async ({ page }) => {
    await page.route('**/api/analista/mantenimiento/usuarios/u-po', (route) => route.fulfill({ status: 200, json: LISTA_USUARIO[0] }));
    await page.goto('/seguridad/usuarios', { waitUntil: 'domcontentloaded' });
    await page.getByRole('button', { name: 'Editar a Product Owner de prueba' }).click();
    await expect(page).toHaveURL(/\/seguridad\/usuarios\/u-po\/editar$/);
    await expect(page.getByRole('heading', { level: 1, name: 'Product Owner de prueba' })).toBeVisible();
    // «1. Datos generales» siempre es la primera sección.
    await expect(page.getByRole('tab').first()).toContainText('Datos generales');
    await expect(page.getByRole('table', { name: 'Usuarios' })).toHaveCount(0);
    await page.getByRole('tab', { name: /Roles/ }).click();
    await expect(page.getByLabel('Asignar Product Owner')).toBeChecked();
    await page.goBack();
    await expect(page.getByRole('heading', { level: 1, name: 'Usuarios' })).toBeVisible();
    await expect(page.getByRole('table', { name: 'Usuarios' })).toBeVisible();
  });

  test('las acciones de un rol se muestran por nombre y no por código', { tag: '@roles' }, async ({ page }) => {
    await page.goto('/seguridad/roles', { waitUntil: 'domcontentloaded' });
    await expect(page.getByRole('heading', { level: 1, name: 'Roles y acciones' })).toBeVisible();
    await expect(page.getByRole('table', { name: 'Roles' }).getByText('Product Owner')).toBeVisible();
    await page.getByRole('button', { name: 'Ver rol Product Owner' }).click();
    await expect(page).toHaveURL(/\/seguridad\/roles\/rol-po$/);
    await expect(page.getByRole('tab').first()).toContainText('Datos generales');
    await page.getByRole('tab', { name: /Acciones/ }).click();
    const panel = page.getByRole('tabpanel');
    await panel.getByLabel('Nombre de la acción').fill('historia');
    await panel.getByRole('button', { name: /Buscar/ }).click();
    await expect(panel.getByLabel('Asignar Aprobar historia')).toBeChecked();
    await expect(panel.getByLabel('Asignar Crear historia')).not.toBeChecked();
    await expect(panel.getByText('historia.aprobar')).toHaveCount(0);
  });
});
