import React from 'react';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ConfirmacionProvider } from '../../Comun/ConfirmacionComponent';

vi.mock('../../Sesion/SesionContext', () => ({ useSesion: () => ({ puede: () => true }) }));
vi.mock('../../../services/seguridadApi', () => ({
  mantenimientoApi: {
    actualizarRol: vi.fn(), crearRol: vi.fn(), eliminarRol: vi.fn(), listarRol: vi.fn(), listarAccion: vi.fn(),
  },
}));

const { mantenimientoApi } = await import('../../../services/seguridadApi');
const { RolesMantenimientoComponent } = await import('../RolesMantenimientoComponent');
const { DetalleRolComponent } = await import('../DetalleRolComponent');
const { EditarRolComponent } = await import('../EditarRolComponent');

const LISTA_ACCION = [
  { codigo: 'historia.ver', nombre: 'Acceder a Historias de usuario' },
  { codigo: 'historia.aprobar', nombre: 'Aprobar historia' },
  { codigo: 'historia.crear', nombre: 'Crear historia' },
];
const LISTA_ROL = [
  { id: 'r-1', nombre: 'Administrador', activo: true, acciones: LISTA_ACCION.map((a) => a.codigo), usuarios: 1 },
  {
    id: 'r-2', nombre: 'Product Owner', descripcion: 'Aprueba historias.', activo: true,
    acciones: ['historia.ver', 'historia.aprobar'], usuarios: 2, creado_en: '2026-11-01T10:00:00Z',
  },
  { id: 'r-3', nombre: 'Auditor', activo: false, acciones: [], usuarios: 0 },
];

const mostrar = (inicio = '/seguridad/roles', alCambiar = vi.fn()) => render(
  <ConfirmacionProvider>
    <MemoryRouter initialEntries={[inicio]}>
      <Routes>
        <Route path="/seguridad/roles" element={<RolesMantenimientoComponent listaRol={LISTA_ROL} alCambiar={alCambiar} />} />
        <Route path="/seguridad/roles/nuevo" element={<EditarRolComponent />} />
        <Route path="/seguridad/roles/:id" element={<DetalleRolComponent />} />
        <Route path="/seguridad/roles/:id/editar" element={<EditarRolComponent />} />
      </Routes>
    </MemoryRouter>
  </ConfirmacionProvider>,
);

describe('Roles y acciones', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mantenimientoApi.listarRol.mockResolvedValue(LISTA_ROL);
    mantenimientoApi.listarAccion.mockResolvedValue(LISTA_ACCION);
  });

  it('muestra los roles en la tabla con su estado y filtra con Buscar', async () => {
    const user = userEvent.setup();
    mostrar();
    const tabla = screen.getByRole('table', { name: 'Roles' });
    expect(within(tabla).getByText('Inactivo')).toBeInTheDocument();
    // El Administrador no se inactiva ni se elimina.
    expect(screen.queryByRole('button', { name: 'Eliminar rol Administrador' })).not.toBeInTheDocument();

    await user.type(screen.getByLabelText('Nombre del rol'), 'product');
    await user.click(screen.getByRole('button', { name: /Buscar/ }));
    expect(within(tabla).getAllByRole('row')).toHaveLength(2);
    expect(within(tabla).getByText('Product Owner')).toBeInTheDocument();
  });

  it('Ver abre la página del rol con «Datos generales» primero y sus acciones de solo lectura', async () => {
    const user = userEvent.setup();
    mostrar();
    await user.click(screen.getByRole('button', { name: 'Ver rol Product Owner' }));
    expect(await screen.findByRole('heading', { name: 'Product Owner' })).toBeInTheDocument();
    const pestana = screen.getAllByRole('tab');
    expect(pestana[0]).toHaveTextContent('Datos generales');
    expect(screen.getByText('Aprueba historias.')).toBeInTheDocument();

    await user.click(screen.getByRole('tab', { name: /Acciones/ }));
    const tabla = screen.getByRole('table', { name: 'Acciones del rol' });
    expect(within(tabla).getAllByText('Asignada')).toHaveLength(2);
    expect(within(tabla).getByRole('checkbox', { name: 'Asignar Crear historia' })).toBeDisabled();
  });

  it('en Editar una acción se asigna de una vez y quitarla pide confirmación', async () => {
    const user = userEvent.setup();
    mantenimientoApi.actualizarRol.mockResolvedValue(LISTA_ROL[1]);
    mostrar('/seguridad/roles/r-2/editar');
    await user.click(await screen.findByRole('tab', { name: /Acciones/ }));

    await user.click(screen.getByRole('checkbox', { name: 'Asignar Crear historia' }));
    await waitFor(() => expect(mantenimientoApi.actualizarRol).toHaveBeenCalledWith(
      'r-2', { acciones: ['historia.ver', 'historia.aprobar', 'historia.crear'] },
    ));

    await user.click(screen.getByRole('checkbox', { name: 'Asignar Aprobar historia' }));
    await user.click(within(await screen.findByRole('alertdialog')).getByRole('button', { name: 'Quitar' }));
    await waitFor(() => expect(mantenimientoApi.actualizarRol).toHaveBeenCalledWith('r-2', { acciones: ['historia.ver'] }));
  });

  it('en Editar «Guardar» guarda solo los datos generales y vuelve al listado', async () => {
    const user = userEvent.setup();
    mantenimientoApi.actualizarRol.mockResolvedValue(LISTA_ROL[1]);
    mostrar('/seguridad/roles/r-2/editar');
    const nombre = await screen.findByLabelText(/Nombre del rol/);
    await user.clear(nombre);
    await user.type(nombre, 'Dueño de producto');
    await user.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mantenimientoApi.actualizarRol).toHaveBeenCalledWith(
      'r-2', { nombre: 'Dueño de producto', descripcion: 'Aprueba historias.' },
    ));
    expect(await screen.findByText('Cambios de «Dueño de producto» guardados.')).toBeInTheDocument();
  });

  it('en Crear todo se guarda al presionar Guardar, acciones incluidas', async () => {
    const user = userEvent.setup();
    mantenimientoApi.crearRol.mockResolvedValue({ id: 'r-9', nombre: 'Negocio', activo: true, acciones: ['historia.ver'] });
    mostrar();
    await user.click(screen.getByRole('button', { name: 'Crear' }));
    await user.type(await screen.findByLabelText(/Nombre del rol/), 'Negocio');
    await user.click(screen.getByRole('tab', { name: /Acciones/ }));
    await user.click(screen.getByRole('checkbox', { name: 'Asignar Acceder a Historias de usuario' }));
    expect(mantenimientoApi.actualizarRol).not.toHaveBeenCalled();

    await user.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mantenimientoApi.crearRol).toHaveBeenCalledWith(
      { nombre: 'Negocio', descripcion: '', acciones: ['historia.ver'] },
    ));
    expect(await screen.findByText('Rol «Negocio» creado.')).toBeInTheDocument();
  });

  it('inactiva un rol tras confirmar', async () => {
    const user = userEvent.setup();
    mantenimientoApi.actualizarRol.mockResolvedValue({ ...LISTA_ROL[1], activo: false });
    mostrar();
    await user.click(screen.getByRole('button', { name: 'Inactivar rol Product Owner' }));
    await user.click(within(await screen.findByRole('alertdialog')).getByRole('button', { name: 'Inactivar' }));
    await waitFor(() => expect(mantenimientoApi.actualizarRol).toHaveBeenCalledWith('r-2', { activo: false }));
  });
});
