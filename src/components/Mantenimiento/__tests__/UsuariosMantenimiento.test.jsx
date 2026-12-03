import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { UsuariosMantenimientoComponent } from '../UsuariosMantenimientoComponent';
import { EditarUsuarioComponent } from '../EditarUsuarioComponent';
import { mantenimientoApi } from '../../../services/seguridadApi';

vi.mock('../../Sesion/SesionContext', () => ({
  useSesion: () => ({ puede: () => true, autenticacion: 'entra', usuario: { id: 'u-admin' } }),
}));
vi.mock('../../../services/seguridadApi', () => ({
  mantenimientoApi: {
    listarUsuario: vi.fn(),
    obtenerUsuario: vi.fn(),
    listarRol: vi.fn(),
    actualizarUsuario: vi.fn(),
  },
}));

const LISTA_ROL = [
  { id: 'rol-po', nombre: 'Product Owner', descripcion: 'Aprueba historias.' },
  { id: 'rol-an', nombre: 'Analista de negocio', descripcion: 'Crea historias.' },
];
const ANA = { id: 'u-ana', usuario: 'ana@ejemplo', nombre: 'Ana Mora', activo: true, roles: [] };
const LUIS = { id: 'u-luis', usuario: 'luis@ejemplo', nombre: 'Luis Vega', activo: true, roles: [{ id: 'rol-po', nombre: 'Product Owner' }] };

const pintar = (inicio = '/seguridad/usuarios') => render(
  <MemoryRouter initialEntries={[inicio]}>
    <Routes>
      <Route path="/seguridad/usuarios" element={<UsuariosMantenimientoComponent listaRol={LISTA_ROL} />} />
      <Route path="/seguridad/usuarios/:id" element={<EditarUsuarioComponent />} />
    </Routes>
  </MemoryRouter>,
);

describe('Seguridad › Usuarios', () => {
  beforeEach(() => {
    mantenimientoApi.listarUsuario.mockResolvedValue([ANA, LUIS]);
    mantenimientoApi.listarRol.mockResolvedValue(LISTA_ROL);
    mantenimientoApi.obtenerUsuario.mockResolvedValue(ANA);
    mantenimientoApi.actualizarUsuario.mockResolvedValue({ ...ANA, roles: [LISTA_ROL[1]] });
  });

  it('filtra por rol, incluida la opción «Sin roles»', async () => {
    pintar();
    expect(await screen.findByText('Luis Vega')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Rol'), { target: { value: '__sin_rol__' } });
    fireEvent.click(screen.getByRole('button', { name: /Buscar/ }));
    expect(screen.getByText('Ana Mora')).toBeInTheDocument();
    expect(screen.queryByText('Luis Vega')).not.toBeInTheDocument();
  });

  it('editar abre solo el formulario y al guardar vuelve al listado con el aviso', async () => {
    pintar();
    fireEvent.click(await screen.findByRole('button', { name: 'Editar a Ana Mora' }));
    expect(await screen.findByRole('heading', { name: 'Editar usuario' })).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();

    fireEvent.click(await screen.findByLabelText(/Analista de negocio/));
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mantenimientoApi.actualizarUsuario).toHaveBeenCalledWith('u-ana', {
      nombre: 'Ana Mora', activo: true, roles: ['rol-an'],
    }));
    expect(await screen.findByText('Cambios de «Ana Mora» guardados.')).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'Usuarios' })).toBeInTheDocument();
  });
});
