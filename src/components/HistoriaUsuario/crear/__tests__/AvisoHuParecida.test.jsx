import React from 'react';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

const permiso = { valor: true };
vi.mock('../../../Sesion/SesionContext', () => ({ useSesion: () => ({ puede: () => permiso.valor }) }));

const { AvisoHuParecidaComponent } = await import('../AvisoHuParecidaComponent');

const HU = { id: '8d0c2f0e-6a52-4b1f-9a55-3c8f1e7b2a10', codigo: 'HU-MAT-CUR-001', titulo: 'Retiro de curso', similitud: 0.923 };

const mostrar = (huParecida) => render(
  <MemoryRouter><AvisoHuParecidaComponent huParecida={huParecida} /></MemoryRouter>,
);

describe('Aviso de HU duplicada en el Paso 2', () => {
  it('nombra la HU existente y ofrece verla o pedir un cambio sobre ella', () => {
    permiso.valor = true;
    mostrar(HU);
    expect(screen.getByText('Ya existe una HU con este requerimiento')).toBeInTheDocument();
    expect(screen.getByText(/92 % de similitud/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Ver HU-MAT-CUR-001' })).toHaveAttribute('href', `/historias/${HU.id}`);
    expect(screen.getByRole('link', { name: 'Solicitar un cambio a esa HU' }))
      .toHaveAttribute('href', `/historias/${HU.id}/solicitar-cambio`);
  });

  it('sin permiso para pedir cambios solo deja ver la HU', () => {
    permiso.valor = false;
    mostrar(HU);
    expect(screen.queryByRole('link', { name: 'Solicitar un cambio a esa HU' })).not.toBeInTheDocument();
  });

  it('si la HU parecida está en proceso ofrece retomarla, no pedir un cambio', () => {
    permiso.valor = true;
    mostrar({ ...HU, codigo: null, estado: 'en_proceso' });
    expect(screen.getByText('Ya se está redactando una HU con este requerimiento')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Abrir la HU en proceso' }))
      .toHaveAttribute('href', `/historias/nueva?flujo=${HU.id}`);
    expect(screen.queryByRole('link', { name: 'Solicitar un cambio a esa HU' })).not.toBeInTheDocument();
  });

  it('sin HU parecida no muestra nada', () => {
    const { container } = mostrar(null);
    expect(container).toBeEmptyDOMElement();
  });
});
