import { expect, test } from './soporte/prueba.js';
import { DOCUMENTOS_VACIO, abrirSinSeguridad } from './soporte/ambiente.js';

const HISTORIA = {
  id: '6f1c2b1e-1a2b-4c3d-8e9f-0a1b2c3d4e5f', number: 'HU-E2E-DOC-001', title: 'Vigencia de póliza ficticia', status: 'aprobada',
  revision: 1, createdAt: '2030-01-01', createdBy: 'Analista de prueba', infoType: 'Minuta', description: 'Ver la vigencia.',
  userStory: { asA: 'persona usuaria ficticia', iWant: 'ver la vigencia', soThat: 'saber si está al día' },
  acceptanceCriteria: [{ id: 'c1', given: 'una póliza ficticia', when: 'abro el resumen', then: 'veo su vigencia' }],
  bitacora: [],
};
const FIRMADA = {
  id: 'a1b2c3d4-0000-4000-8000-000000000001', tipo: 'firmada', revision: 1, nombre: 'HU firmada.pdf', formato: 'PDF',
  extension: '.pdf', tamano: 2048, motivo: null, leccion: null, subido_por: 'Product Owner de prueba', subido_en: '2030-01-02T10:00:00Z',
};
const ADENDA = {
  ...FIRMADA, id: 'a1b2c3d4-0000-4000-8000-000000000002', tipo: 'adenda', nombre: 'Adenda.docx', formato: 'Word',
  extension: '.docx', motivo: 'Se corrige el nombre de la pantalla.', leccion: 'Confirmar el nombre exacto de cada pantalla.',
};
const PDF = { name: 'HU firmada.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.7 prueba') };
const DOCX = { name: 'Adenda.docx', mimeType: 'application/octet-stream', buffer: Buffer.from('PK prueba') };

// Documentos de la HU: la firmada la deja cerrada a revisiones; la adenda exige la lección aprendida.
test.describe('Documentos de la HU', { tag: ['@historias', '@documentos'] }, () => {
  test('adjunta la HU firmada y una adenda con su lección', async ({ page }) => {
    let documentos = { ...DOCUMENTOS_VACIO };
    let historia = { ...HISTORIA };
    const enviados = [];
    await abrirSinSeguridad(page, '/', { listaHistoria: [historia] });
    await page.route('**/api/analista/historias', (route) => route.fulfill({ status: 200, json: route.request().method() === 'GET' ? [historia] : {} }));
    await page.route('**/api/analista/historias/*/documentos', async (route) => {
      if (route.request().method() === 'POST') {
        const cuerpo = route.request().postDataBuffer().toString('latin1');
        enviados.push(cuerpo);
        const esAdenda = cuerpo.includes('name="tipo"\r\n\r\nadenda');
        documentos = esAdenda
          ? { ...documentos, documentos: [FIRMADA, ADENDA], resumen: { ...documentos.resumen, adendas: 1 } }
          : { ...documentos, documentos: [FIRMADA], resumen: { firmada: true, firmada_en: FIRMADA.subido_en, adendas: 0 } };
        historia = { ...historia, documentos: documentos.resumen };
        return route.fulfill({ status: 201, json: esAdenda ? ADENDA : FIRMADA });
      }
      return route.fulfill({ status: 200, json: documentos });
    });
    await page.evaluate((datos) => localStorage.setItem('historias_usuario_prototipo', JSON.stringify([datos])), historia);

    await test.step('Ver solo consulta: no ofrece adjuntar', async () => {
      await page.goto(`/historias/${HISTORIA.id}`, { waitUntil: 'domcontentloaded' });
      await page.getByRole('tab', { name: /Documentos/ }).click();
      await expect(page.getByRole('table', { name: 'Documentos de la HU' })).toBeVisible();
      await expect(page.getByRole('button', { name: 'Adjuntar documento' })).toHaveCount(0);
    });

    await test.step('En Editar adjunta la HU firmada con «Adjuntar documento»', async () => {
      await page.goto(`/historias/${HISTORIA.id}/editar`, { waitUntil: 'domcontentloaded' });
      await page.getByRole('tab', { name: /Documentos/ }).click();
      await page.getByRole('button', { name: 'Adjuntar documento' }).click();
      const formulario = page.getByRole('dialog', { name: 'Adjuntar documento' });
      await formulario.getByLabel(/Tipo de documento/).selectOption('firmada');
      await formulario.getByLabel(/Archivo/).setInputFiles(PDF);
      await formulario.getByRole('button', { name: 'Adjuntar', exact: true }).click();
      // Firmada: la HU queda cerrada y Editar pasa a «solo documentos».
      await expect(page.getByText(/aquí solo se adjuntan o eliminan documentos/)).toBeVisible();
      await expect(page.getByRole('table', { name: 'Documentos de la HU' }).getByText('HU firmada.pdf')).toBeVisible();
      // El estado de la HU está en «1. Datos generales».
      await page.getByRole('tab', { name: /Datos generales/ }).click();
      await expect(page.getByRole('tabpanel').getByText('Firmada', { exact: false }).first()).toBeVisible();
      await page.getByRole('tab', { name: /Documentos/ }).click();
    });

    await test.step('La adenda no se adjunta sin la lección aprendida', async () => {
      await page.getByRole('button', { name: 'Adjuntar documento' }).click();
      const formulario = page.getByRole('dialog', { name: 'Adjuntar documento' });
      await formulario.getByLabel(/Tipo de documento/).selectOption('adenda');
      await formulario.getByLabel(/Archivo/).setInputFiles(DOCX);
      await formulario.getByLabel(/Qué cambia/).fill(ADENDA.motivo);
      await formulario.getByRole('button', { name: 'Adjuntar', exact: true }).click();
      await expect(formulario.getByText(/lección aprendida es obligatoria/)).toBeVisible();
      expect(enviados).toHaveLength(1);

      await formulario.getByLabel(/Categoría/).selectOption('Datos requeridos');
      await formulario.getByLabel(/Lección aprendida/).fill(ADENDA.leccion);
      await formulario.getByRole('button', { name: 'Adjuntar', exact: true }).click();
      await expect(page.getByText(/se guardó la lección aprendida/)).toBeVisible();
      expect(enviados[1]).toContain(ADENDA.leccion);
      await expect(page.getByText(`Lección aprendida: ${ADENDA.leccion}`, { exact: false })).toBeVisible();
    });
  });

  test('una HU firmada no admite cambios: Editar solo abre sus documentos', async ({ page }) => {
    const firmada = { ...HISTORIA, documentos: { firmada: true, firmada_en: FIRMADA.subido_en, adendas: 1 } };
    await abrirSinSeguridad(page, '/', { listaHistoria: [firmada] });
    await page.evaluate((datos) => localStorage.setItem('historias_usuario_prototipo', JSON.stringify([datos])), firmada);

    await page.goto('/historias', { waitUntil: 'domcontentloaded' });
    const tarjeta = page.getByRole('table', { name: 'Historias de usuario' }).getByRole('row').filter({ hasText: HISTORIA.title });
    await expect(tarjeta.getByText('Firmada')).toBeVisible();
    await expect(tarjeta.getByText('Con adenda')).toBeVisible();
    await expect(tarjeta.getByRole('button', { name: 'Editar' })).toHaveCount(1);
    await expect(tarjeta.getByRole('button', { name: 'Solicitar cambio' })).toHaveCount(0);

    await page.goto(`/historias/${HISTORIA.id}/editar`, { waitUntil: 'domcontentloaded' });
    await expect(page.getByText(/aquí solo se adjuntan o eliminan documentos/)).toBeVisible();
    await expect(page.getByRole('button', { name: 'Guardar' })).toHaveCount(0);
  });
});
