import React from 'react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { sistemasApi } from '../../../services/sistemasApi.js';
import { ListaSistemaComponent } from '../ListaSistemaComponent';
import { RegistrarSistemaComponent } from '../RegistrarSistemaComponent';
import { FuenteSistemaComponent } from '../FuenteSistemaComponent';

const resumen = (aprobadas) => ({ glosario: { aprobadas, total: aprobadas }, regla: { aprobadas, total: aprobadas + 1 }, modulo: { aprobadas: 0, total: 0 } });
const SISTEMA = {
  id: '11111111-1111-1111-1111-111111111111', nombre: 'Matrícula Demo', descripcion: 'Estudiantes y notas',
  repositorio_url: 'https://github.com/org/matricula.git', rama: 'main', estado: 'activo', aparece_en_hu: true,
  resumen: resumen(2), pendientes: 0, cambios: 1,
};

const conRutas = (inicial, elemento) => render(
  <MemoryRouter initialEntries={[inicial]}>
    <Routes>
      <Route path="/mantenimiento/sistemas" element={<ListaSistemaComponent />} />
      <Route path="/mantenimiento/sistemas/nuevo" element={elemento ?? <RegistrarSistemaComponent />} />
      <Route path="/mantenimiento/sistemas/:id" element={<FuenteSistemaComponent />} />
    </Routes>
  </MemoryRouter>,
);

describe('Mantenimiento › Sistemas', () => {
  it('lista los sistemas con sus fuentes aprobadas y filtra los que requieren atención', async () => {
    vi.mocked(sistemasApi.listar).mockResolvedValueOnce({ sistemas: [
      SISTEMA,
      { ...SISTEMA, id: '22222222-2222-2222-2222-222222222222', nombre: 'Biblioteca Demo', estado: 'borrador', aparece_en_hu: false, cambios: 0, pendientes: 4 },
    ] });
    const user = userEvent.setup();
    conRutas('/mantenimiento/sistemas');

    const fila = (await screen.findByText('Matrícula Demo')).closest('tr');
    expect(within(fila).getByText('Activo')).toBeInTheDocument();
    expect(within(fila).getByText(/1 cambiaron en el código/)).toBeInTheDocument();
    // El repositorio y las fuentes aprobadas se ven en el detalle, no en la tabla.
    expect(within(fila).queryByText('2 términos · 2 reglas')).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText('Estado'), 'activos');
    await user.click(screen.getByRole('button', { name: /Buscar/ }));
    expect(screen.queryByText('Biblioteca Demo')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Limpiar/ }));
    expect(await screen.findByText('Biblioteca Demo')).toBeInTheDocument();
  });

  it('valida el repositorio antes de registrar y abre las fuentes propuestas', async () => {
    vi.mocked(sistemasApi.registrar).mockResolvedValueOnce({ id: SISTEMA.id, revision: { nuevas: 5, cambios: 0, aviso: null } });
    vi.mocked(sistemasApi.obtener).mockResolvedValue({ ...SISTEMA, fuentes: { regla: [], glosario: [], modulo: [] } });
    const user = userEvent.setup();
    conRutas('/mantenimiento/sistemas/nuevo');

    await user.type(screen.getByLabelText(/Nombre del sistema/), 'Biblioteca Demo');
    await user.type(screen.getByLabelText(/^Repositorio/), 'http://github.com/org/b.git');
    await user.click(screen.getByRole('button', { name: /Registrar y proponer fuentes/ }));
    expect(screen.getByText(/dirección https/)).toBeInTheDocument();
    expect(sistemasApi.registrar).not.toHaveBeenCalled();

    await user.clear(screen.getByLabelText(/^Repositorio/));
    await user.type(screen.getByLabelText(/^Repositorio/), 'https://github.com/org/b.git');
    await user.click(screen.getByRole('button', { name: /Registrar y proponer fuentes/ }));
    expect(sistemasApi.registrar).toHaveBeenCalledWith(expect.objectContaining({ nombre: 'Biblioteca Demo', rama: 'main' }));
    expect(await screen.findByText(/5 propuestas nuevas/)).toBeInTheDocument();
  });

  it('muestra el cambio del código y permite aceptarlo', async () => {
    const regla = {
      id: '33333333-3333-3333-3333-333333333333', tipo: 'regla', clave: 'RN-MAT-01', titulo: 'Máximo de créditos',
      texto: 'No más de 18 créditos.', evidencia: 'web/src/models/regla.ts · MAXIMO_CREDITO_PERIODO', confianza: 98,
      estado: 'cambio', valor: '18', valor_codigo: '20',
    };
    vi.mocked(sistemasApi.obtener).mockResolvedValue({ ...SISTEMA, fuentes: { regla: [regla], glosario: [], modulo: [] } });
    vi.mocked(sistemasApi.decidir).mockResolvedValueOnce({ ...regla, estado: 'aprobada' });
    const user = userEvent.setup();
    conRutas(`/mantenimiento/sistemas/${SISTEMA.id}`);

    expect(await screen.findByText('Fuentes de Matrícula Demo')).toBeInTheDocument();
    expect(screen.getByText('20')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Publicar cambios/ })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Aceptar cambio' }));
    expect(sistemasApi.decidir).toHaveBeenCalledWith(SISTEMA.id, regla.id, { accion: 'aceptar_cambio' });
  });
});
