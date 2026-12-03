import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AccionesHistoriaComponent } from '../AccionesHistoriaComponent';

const manejadores = () => ({ onVer: vi.fn(), onEditar: vi.fn(), onSolicitarCambio: vi.fn(), onEliminar: vi.fn() });

describe('acciones de una HU (íconos)', () => {
  afterEach(() => { cleanup(); vi.clearAllMocks(); });

  it('cada ícono tiene nombre accesible y descripción emergente; descargar ya no está en la tarjeta', () => {
    render(<AccionesHistoriaComponent story={{ id: 'a', status: 'aprobada', number: 'HU-1' }} {...manejadores()} />);
    ['Ver', 'Editar', 'Solicitar cambio'].forEach((nombre) => {
      expect(screen.getByRole('button', { name: nombre })).toHaveAttribute('data-tooltip', nombre);
    });
    expect(screen.getByRole('button', { name: /Eliminar historia/ })).toBeInTheDocument();
    // Una HU puede tener varios archivos: se descargan desde Detalle › Documentos.
    expect(screen.queryByRole('button', { name: 'Descargar' })).not.toBeInTheDocument();
  });

  it('antes de aprobarse no ofrece Solicitar cambio pero sí Editar', () => {
    render(<AccionesHistoriaComponent story={{ id: 'a', status: 'revisada' }} {...manejadores()} />);
    expect(screen.queryByRole('button', { name: 'Solicitar cambio' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Editar' })).toBeInTheDocument();
  });

  it('una HU firmada ofrece Ver y Editar (solo sus documentos), sin solicitar cambio ni eliminar', () => {
    render(<AccionesHistoriaComponent story={{ id: 'a', status: 'aprobada', documentos: { firmada: true } }} {...manejadores()} />);
    expect(screen.getAllByRole('button').map((boton) => boton.getAttribute('aria-label'))).toEqual(['Ver', 'Editar']);
  });

  it('avisa qué acción se eligió', async () => {
    const user = userEvent.setup();
    const acciones = manejadores();
    const story = { id: 'a', status: 'aprobada' };
    render(<AccionesHistoriaComponent story={story} {...acciones} />);
    await user.click(screen.getByRole('button', { name: 'Editar' }));
    await user.click(screen.getByRole('button', { name: 'Solicitar cambio' }));
    expect(acciones.onEditar).toHaveBeenCalledWith(story);
    expect(acciones.onSolicitarCambio).toHaveBeenCalledWith(story);
  });
});
