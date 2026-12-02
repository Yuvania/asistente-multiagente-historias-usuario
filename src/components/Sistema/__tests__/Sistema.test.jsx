import React from 'react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { sistemasApi } from '../../../services/sistemasApi.js';
import { ListaSistemaComponent } from '../ListaSistemaComponent';
import { RegistrarSistemaComponent } from '../RegistrarSistemaComponent';
import { FuenteSistemaComponent } from '../FuenteSistemaComponent';

const SISTEMA = {
  id: '11111111-1111-1111-1111-111111111111', nombre: 'Matrícula Demo', descripcion: 'Estudiantes y notas',
  repositorio_url: 'https://github.com/org/matricula.git', rama: 'main', estado: 'activo', aparece_en_hu: true,
  resumen: { glosario: { total: 2 }, regla: { total: 1 } },
};
const TERMINO = { id: '33333333-3333-3333-3333-333333333333', tipo: 'glosario', titulo: 'Estudiante', texto: 'Persona matriculada.', origen: 'codigo' };
const OTRO = { id: '44444444-4444-4444-4444-444444444444', tipo: 'glosario', titulo: 'Periodo', texto: 'Ciclo lectivo.', origen: 'manual' };
const conFuente = (glosario = [TERMINO, OTRO]) => ({ ...SISTEMA, fuentes: { glosario, regla: [] } });

const conRutas = (inicial) => render(
  <MemoryRouter initialEntries={[inicial]}>
    <Routes>
      <Route path="/mantenimiento/sistemas" element={<ListaSistemaComponent />} />
      <Route path="/mantenimiento/sistemas/nuevo" element={<RegistrarSistemaComponent />} />
      <Route path="/mantenimiento/sistemas/:id" element={<FuenteSistemaComponent />} />
    </Routes>
  </MemoryRouter>,
);

describe('Mantenimiento › Sistemas', () => {
  it('lista los sistemas con sus fuentes y filtra por nombre', async () => {
    vi.mocked(sistemasApi.listar).mockResolvedValueOnce({ sistemas: [
      SISTEMA,
      { ...SISTEMA, id: '22222222-2222-2222-2222-222222222222', nombre: 'Biblioteca Demo', resumen: {} },
    ] });
    const user = userEvent.setup();
    conRutas('/mantenimiento/sistemas');

    const fila = (await screen.findByText('Matrícula Demo')).closest('tr');
    expect(within(fila).getByText('2 términos · 1 regla')).toBeInTheDocument();
    expect(screen.queryByLabelText('Estado')).not.toBeInTheDocument();
    await user.type(screen.getByLabelText('Nombre del sistema'), 'matricula');
    await user.click(screen.getByRole('button', { name: /Buscar/ }));
    expect(screen.queryByText('Biblioteca Demo')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Limpiar/ }));
    expect(await screen.findByText('Biblioteca Demo')).toBeInTheDocument();
  });

  it('valida el repositorio antes de crear y abre las fuentes generadas', async () => {
    vi.mocked(sistemasApi.registrar).mockResolvedValueOnce({ id: SISTEMA.id, revision: { nuevas: 5, actualizadas: 0, quitadas: 0, aviso: null } });
    vi.mocked(sistemasApi.obtener).mockResolvedValue(conFuente([]));
    const user = userEvent.setup();
    conRutas('/mantenimiento/sistemas/nuevo');

    await user.type(screen.getByLabelText(/Nombre del sistema/), 'Biblioteca Demo');
    await user.type(screen.getByLabelText(/^Repositorio/), 'http://github.com/org/b.git');
    await user.click(screen.getByRole('button', { name: 'Crear' }));
    expect(screen.getByText(/dirección https/)).toBeInTheDocument();
    expect(sistemasApi.registrar).not.toHaveBeenCalled();

    await user.clear(screen.getByLabelText(/^Repositorio/));
    await user.type(screen.getByLabelText(/^Repositorio/), 'https://github.com/org/b.git');
    await user.click(screen.getByRole('button', { name: 'Crear' }));
    expect(sistemasApi.registrar).toHaveBeenCalledWith(expect.objectContaining({ nombre: 'Biblioteca Demo', rama: 'main' }));
    expect(await screen.findByText(/5 nuevas\. Lo que usted agregó/)).toBeInTheDocument();
  });

  it('muestra solo Acciones, Término y Descripción, sin evidencia ni confianza', async () => {
    vi.mocked(sistemasApi.obtener).mockResolvedValue(conFuente());
    conRutas(`/mantenimiento/sistemas/${SISTEMA.id}`);

    const tabla = await screen.findByRole('table');
    const titulo = within(tabla).getAllByRole('columnheader').map((celda) => celda.textContent);
    expect(titulo).toEqual(['Acciones', 'Término', 'Descripción']);
    expect(within(tabla).getByText('Estudiante')).toBeInTheDocument();
    expect(screen.queryByText(/Confianza|Evidencia|Aprobar|Publicar/)).not.toBeInTheDocument();
  });

  it('agrega, edita y elimina términos', async () => {
    vi.mocked(sistemasApi.obtener).mockResolvedValue(conFuente());
    vi.mocked(sistemasApi.crearFuente).mockResolvedValueOnce({ ...OTRO, id: 'nuevo', titulo: 'Beca' });
    vi.mocked(sistemasApi.editarFuente).mockResolvedValueOnce({ ...TERMINO, origen: 'manual' });
    vi.mocked(sistemasApi.eliminarFuente).mockResolvedValueOnce(null);
    const user = userEvent.setup();
    conRutas(`/mantenimiento/sistemas/${SISTEMA.id}`);

    await user.click(await screen.findByRole('button', { name: 'Crear' }));
    let dialogo = screen.getByRole('dialog');
    await user.type(within(dialogo).getByLabelText(/^Término/), 'Beca');
    await user.type(within(dialogo).getByLabelText(/^Descripción/), 'Descuento en la matrícula.');
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar' }));
    expect(sistemasApi.crearFuente).toHaveBeenCalledWith(SISTEMA.id, { tipo: 'glosario', titulo: 'Beca', texto: 'Descuento en la matrícula.' });

    await user.click(await screen.findByRole('button', { name: 'Editar Estudiante' }));
    dialogo = screen.getByRole('dialog');
    expect(within(dialogo).getByText(/la revisión automática del código ya no lo cambia/)).toBeInTheDocument();
    const descripcion = within(dialogo).getByLabelText(/^Descripción/);
    await user.clear(descripcion);
    await user.type(descripcion, 'Persona con matrícula activa.');
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar' }));
    expect(sistemasApi.editarFuente).toHaveBeenCalledWith(SISTEMA.id, TERMINO.id, { titulo: 'Estudiante', texto: 'Persona con matrícula activa.' });

    await user.click(await screen.findByRole('button', { name: 'Eliminar Periodo' }));
    expect(sistemasApi.eliminarFuente).toHaveBeenCalledWith(SISTEMA.id, OTRO.id);
  });

  it('muestra el error del servidor al intentar duplicar un término', async () => {
    vi.mocked(sistemasApi.obtener).mockResolvedValue(conFuente());
    vi.mocked(sistemasApi.crearFuente).mockRejectedValueOnce(new Error('Ya existe «Estudiante». Edítelo en lugar de agregarlo otra vez.'));
    const user = userEvent.setup();
    conRutas(`/mantenimiento/sistemas/${SISTEMA.id}`);

    await user.click(await screen.findByRole('button', { name: 'Crear' }));
    const dialogo = screen.getByRole('dialog');
    await user.type(within(dialogo).getByLabelText(/^Término/), 'estudiante');
    await user.type(within(dialogo).getByLabelText(/^Descripción/), 'Otra definición.');
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar' }));
    expect(await within(dialogo).findByText(/Ya existe «Estudiante»/)).toBeInTheDocument();
  });

  it('avisa cuando no hay acceso al código (repositorio privado sin credencial)', async () => {
    const aviso = 'Sin acceso al repositorio: parece privado y falta la credencial de Azure DevOps.';
    vi.mocked(sistemasApi.listar).mockResolvedValueOnce({ sistemas: [{ ...SISTEMA, aviso_codigo: aviso }] });
    conRutas('/mantenimiento/sistemas');
    const fila = (await screen.findByText('Matrícula Demo')).closest('tr');
    expect(within(fila).getByText('Sin acceso al código')).toBeInTheDocument();
  });

  it('el detalle explica el aviso de acceso al código', async () => {
    const aviso = 'Sin acceso al repositorio: parece privado y falta la credencial de Azure DevOps.';
    vi.mocked(sistemasApi.obtener).mockResolvedValue({ ...conFuente(), aviso_codigo: aviso });
    conRutas(`/mantenimiento/sistemas/${SISTEMA.id}`);
    expect(await screen.findByText('No se pudo leer el código')).toBeInTheDocument();
    expect(screen.getByText(/falta la credencial de Azure DevOps/)).toBeInTheDocument();
  });

  it('no tiene botón para revisar el código: muestra la revisión automática', async () => {
    vi.mocked(sistemasApi.obtener).mockResolvedValue({
      ...conFuente(), revisado_en: '2026-12-02T10:00:00+00:00', proxima_revision: '2026-12-17T10:00:00+00:00', revision_dia: 15,
    });
    conRutas(`/mantenimiento/sistemas/${SISTEMA.id}`);

    expect(await screen.findByText(/próxima: 17 dic/)).toBeInTheDocument();
    expect(screen.getByText(/cada 15 días/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Revisar el código/ })).not.toBeInTheDocument();
  });
});
