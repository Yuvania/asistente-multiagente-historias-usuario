import React from 'react';
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import App from '../../../App.jsx';

const KEY = 'historias_usuario_prototipo';
const BASE = {
  id: '7c1d2e3f-4a5b-4c6d-8e9f-0a1b2c3d4e5f', number: 'HU-VER-001', title: 'Consulta ficticia', status: 'revisada',
  createdAt: '2026-11-01', infoType: 'Minuta', description: 'Requerimiento ficticio', analisisDesactualizado: true,
  userStory: { asA: 'a', iWant: 'b', soThat: 'c' }, acceptanceCriteria: [{ id: 'c1', given: 'g', when: 'w', then: 't' }],
  bitacora: [{ fecha: '2026-11-01', autor: 'Redactor', tipo: 'dependencia', texto: 'Depende del módulo de pagos.', estado: 'abierto' }],
};

const abrir = (ruta, historia = BASE) => {
  localStorage.setItem(KEY, JSON.stringify([historia]));
  window.history.replaceState({}, '', ruta);
  return render(<App />);
};

// Ver solo consulta; todo lo que cambia algo está en Editar.
describe('Ver una HU es solo consulta', () => {
  beforeEach(() => localStorage.clear());
  afterEach(() => cleanup());

  it('en Ver no hay acciones: ni volver a analizar, ni marcar observaciones, ni adjuntar documentos', async () => {
    const user = userEvent.setup();
    abrir(`/historias/${BASE.id}`);
    expect(await screen.findByText(/Se vuelve a analizar desde Editar/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Volver a analizar/ })).not.toBeInTheDocument();
    await user.click(screen.getByRole('tab', { name: /Observaciones/ }));
    expect(screen.getByText('Depende del módulo de pagos.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Marcar como atendido' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('tab', { name: /Documentos/ }));
    expect(screen.queryByRole('button', { name: 'Adjuntar documento' })).not.toBeInTheDocument();
  });

  it('en Editar están las acciones y la sección Documentos', async () => {
    const user = userEvent.setup();
    abrir(`/historias/${BASE.id}/editar`);
    expect(await screen.findByRole('button', { name: /Volver a analizar/ })).toBeInTheDocument();
    await user.click(screen.getByRole('tab', { name: /Observaciones/ }));
    await user.click(screen.getByRole('button', { name: 'Marcar como atendido' }));
    expect(JSON.parse(localStorage.getItem(KEY))[0].bitacora[0].estado).toBe('atendido');
    expect(screen.getByRole('tab', { name: /Documentos/ })).toBeInTheDocument();
  });

  it('Editar de una HU firmada solo permite los documentos', async () => {
    abrir(`/historias/${BASE.id}/editar`, { ...BASE, status: 'aprobada', analisisDesactualizado: false, documentos: { firmada: true } });
    const aviso = await screen.findByText(/aquí solo se adjuntan o eliminan documentos/);
    expect(aviso).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Guardar' })).not.toBeInTheDocument();
    const panel = screen.getByRole('tabpanel');
    expect(within(panel).getByRole('table', { name: 'Documentos de la HU' })).toBeInTheDocument();
  });
});
