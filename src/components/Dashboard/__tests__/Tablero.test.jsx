import React from 'react';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { TableroComponent } from '../TableroComponent';

const sesion = { acciones: [] };
vi.mock('../../Sesion/SesionContext', () => ({
  useSesion: () => ({
    seguridad: true,
    usuario: { nombre: 'Persona', acciones: sesion.acciones },
    puede: (accion) => sesion.acciones.includes(accion),
  }),
}));
vi.mock('../../../hooks/usePendientes', () => ({ usePendientes: () => ({ por_decidir: [] }) }));

const pintar = () => render(<MemoryRouter><TableroComponent /></MemoryRouter>);

describe('Inicio según los permisos', () => {
  beforeEach(() => { sesion.acciones = []; });

  it('sin ningún rol explica qué hacer y no muestra historias ni el botón de crear', () => {
    pintar();
    expect(screen.getByText('Su usuario todavía no tiene un rol')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Nueva historia/ })).not.toBeInTheDocument();
    expect(screen.queryByText('Aprobadas')).not.toBeInTheDocument();
  });

  it('quien solo consulta ve las historias pero no puede crear', () => {
    sesion.acciones = ['historia.ver'];
    pintar();
    expect(screen.getByText('Aprobadas')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Nueva historia/ })).not.toBeInTheDocument();
  });

  it('quien crea historias ve el botón «Nueva historia»', () => {
    sesion.acciones = ['historia.ver', 'historia.crear'];
    pintar();
    expect(screen.getByRole('button', { name: /Nueva historia/ })).toBeInTheDocument();
  });
});
