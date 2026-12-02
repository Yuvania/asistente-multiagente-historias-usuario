import React from 'react';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ConfirmacionProvider } from '../../Comun/ConfirmacionComponent';

vi.mock('../../Sesion/SesionContext', () => ({ useSesion: () => ({ puede: () => true }) }));
vi.mock('../../../services/seguridadApi', () => ({
  mantenimientoApi: { actualizarRol: vi.fn(), crearRol: vi.fn(), eliminarRol: vi.fn() },
}));

const { mantenimientoApi } = await import('../../../services/seguridadApi');
const { RolesMantenimientoComponent } = await import('../RolesMantenimientoComponent');

const LISTA_ACCION = [
  { codigo: 'historia.ver', nombre: 'Acceder a Historias de usuario' },
  { codigo: 'historia.aprobar', nombre: 'Aprobar historia' },
  { codigo: 'historia.crear', nombre: 'Crear historia' },
];
const LISTA_ROL = [
  { id: 'r-1', nombre: 'Administrador', activo: true, acciones: LISTA_ACCION.map((a) => a.codigo), usuarios: 1 },
  { id: 'r-2', nombre: 'Product Owner', activo: true, acciones: ['historia.ver', 'historia.aprobar'], usuarios: 2 },
  { id: 'r-3', nombre: 'Auditor', activo: false, acciones: [], usuarios: 0 },
];

const mostrar = (alCambiar = vi.fn()) => render(
  <ConfirmacionProvider>
    <RolesMantenimientoComponent listaRol={LISTA_ROL} listaAccion={LISTA_ACCION} alCambiar={alCambiar} />
  </ConfirmacionProvider>,
);

describe('Roles y acciones', () => {
  beforeEach(() => vi.clearAllMocks());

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

  it('asigna acciones desde su ventana, con su estado y el filtro de asignadas', async () => {
    const user = userEvent.setup();
    mantenimientoApi.actualizarRol.mockResolvedValue({ ...LISTA_ROL[1], acciones: ['historia.ver', 'historia.aprobar', 'historia.crear'] });
    mostrar();
    await user.click(screen.getByRole('button', { name: 'Acciones del rol Product Owner' }));
    const dialogo = await screen.findByRole('dialog', { name: 'Acciones del rol: Product Owner' });
    const tabla = within(dialogo).getByRole('table', { name: 'Acciones del rol' });
    expect(within(tabla).getAllByText('Asignada')).toHaveLength(2);
    expect(within(tabla).getByText('No asignada')).toBeInTheDocument();

    await user.selectOptions(within(dialogo).getByLabelText('Asignación'), 'no_asignada');
    await user.click(within(dialogo).getByRole('button', { name: /Buscar/ }));
    expect(within(tabla).getAllByRole('row')).toHaveLength(2);

    await user.click(within(dialogo).getByRole('checkbox', { name: 'Asignar Crear historia' }));
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mantenimientoApi.actualizarRol).toHaveBeenCalledWith(
      'r-2', { acciones: expect.arrayContaining(['historia.ver', 'historia.aprobar', 'historia.crear']) },
    ));
  });

  it('inactiva un rol tras confirmar y crea uno solo con el nombre', async () => {
    const user = userEvent.setup();
    mantenimientoApi.actualizarRol.mockResolvedValue({ ...LISTA_ROL[1], activo: false });
    mantenimientoApi.crearRol.mockResolvedValue({ id: 'r-9', nombre: 'Negocio', activo: true, acciones: [] });
    mostrar();
    await user.click(screen.getByRole('button', { name: 'Inactivar rol Product Owner' }));
    await user.click(within(await screen.findByRole('alertdialog')).getByRole('button', { name: 'Inactivar' }));
    await waitFor(() => expect(mantenimientoApi.actualizarRol).toHaveBeenCalledWith('r-2', { activo: false }));

    await user.click(screen.getByRole('button', { name: 'Crear' }));
    const dialogo = await screen.findByRole('dialog', { name: 'Crear rol' });
    await user.type(within(dialogo).getByLabelText(/Nombre del rol/), 'Negocio');
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mantenimientoApi.crearRol).toHaveBeenCalledWith({ nombre: 'Negocio', acciones: [] }));
  });
});
