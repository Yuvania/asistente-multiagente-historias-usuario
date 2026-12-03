import React from 'react';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { UsuariosMantenimientoComponent } from '../UsuariosMantenimientoComponent';
import { EditarUsuarioComponent } from '../EditarUsuarioComponent';
import { DetalleUsuarioComponent } from '../DetalleUsuarioComponent';
import { ConfirmacionProvider } from '../../Comun/ConfirmacionComponent';
import { mantenimientoApi } from '../../../services/seguridadApi';

const sesion = vi.hoisted(() => ({ autenticacion: 'entra' }));
vi.mock('../../Sesion/SesionContext', () => ({
  useSesion: () => ({ puede: () => true, autenticacion: sesion.autenticacion, usuario: { id: 'u-admin' } }),
}));
vi.mock('../../../services/seguridadApi', () => ({
  mantenimientoApi: {
    listarUsuario: vi.fn(),
    obtenerUsuario: vi.fn(),
    listarRol: vi.fn(),
    actualizarUsuario: vi.fn(),
    crearUsuario: vi.fn(),
  },
}));

const LISTA_ROL = [
  { id: 'rol-po', nombre: 'Product Owner', descripcion: 'Aprueba historias.' },
  { id: 'rol-an', nombre: 'Analista de negocio', descripcion: 'Crea historias.' },
];
const ANA = { id: 'u-ana', usuario: 'ana@ejemplo', nombre: 'Ana Mora', activo: true, roles: [] };
const LUIS = { id: 'u-luis', usuario: 'luis@ejemplo', nombre: 'Luis Vega', activo: true, roles: [{ id: 'rol-po', nombre: 'Product Owner' }] };

const pintar = (inicio = '/seguridad/usuarios') => render(
  <ConfirmacionProvider>
    <MemoryRouter initialEntries={[inicio]}>
      <Routes>
        <Route path="/seguridad/usuarios" element={<UsuariosMantenimientoComponent listaRol={LISTA_ROL} />} />
        <Route path="/seguridad/usuarios/nuevo" element={<EditarUsuarioComponent />} />
        <Route path="/seguridad/usuarios/:id" element={<DetalleUsuarioComponent />} />
        <Route path="/seguridad/usuarios/:id/editar" element={<EditarUsuarioComponent />} />
      </Routes>
    </MemoryRouter>
  </ConfirmacionProvider>,
);

describe('Seguridad › Usuarios', () => {
  beforeEach(() => {
    mantenimientoApi.listarUsuario.mockResolvedValue([ANA, LUIS]);
    mantenimientoApi.listarRol.mockResolvedValue(LISTA_ROL);
    mantenimientoApi.obtenerUsuario.mockResolvedValue(ANA);
    mantenimientoApi.actualizarUsuario.mockResolvedValue({ ...ANA, roles: [LISTA_ROL[1]] });
    mantenimientoApi.crearUsuario.mockResolvedValue({ ...ANA, id: 'u-nuevo' });
    sesion.autenticacion = 'entra';
  });

  it('filtra por rol, incluida la opción «Sin roles»', async () => {
    pintar();
    expect(await screen.findByText('Luis Vega')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Rol'), { target: { value: '__sin_rol__' } });
    fireEvent.click(screen.getByRole('button', { name: /Buscar/ }));
    expect(screen.getByText('Ana Mora')).toBeInTheDocument();
    expect(screen.queryByText('Luis Vega')).not.toBeInTheDocument();
  });

  it('Ver abre la página del usuario con «Datos generales» primero y sus roles de solo lectura', async () => {
    mantenimientoApi.obtenerUsuario.mockResolvedValue(LUIS);
    pintar();
    fireEvent.click(await screen.findByRole('button', { name: 'Ver a Luis Vega' }));
    expect(await screen.findByRole('heading', { name: 'Luis Vega' })).toBeInTheDocument();
    expect(screen.queryByRole('table', { name: 'Usuarios' })).not.toBeInTheDocument();
    expect(screen.getAllByRole('tab')[0]).toHaveTextContent('Datos generales');

    fireEvent.click(screen.getByRole('tab', { name: /Roles/ }));
    expect(screen.getByRole('checkbox', { name: 'Asignar Product Owner' })).toBeChecked();
    expect(screen.getByRole('checkbox', { name: 'Asignar Product Owner' })).toBeDisabled();
  });

  it('en Editar un rol se asigna de una vez y quitarlo pide confirmación', async () => {
    mantenimientoApi.obtenerUsuario.mockResolvedValue(LUIS);
    pintar('/seguridad/usuarios/u-luis/editar');
    fireEvent.click(await screen.findByRole('tab', { name: /Roles/ }));

    fireEvent.click(screen.getByRole('checkbox', { name: 'Asignar Analista de negocio' }));
    await waitFor(() => expect(mantenimientoApi.actualizarUsuario).toHaveBeenCalledWith('u-luis', { roles: ['rol-po', 'rol-an'] }));

    fireEvent.click(screen.getByRole('checkbox', { name: 'Asignar Product Owner' }));
    fireEvent.click(within(await screen.findByRole('alertdialog')).getByRole('button', { name: 'Quitar' }));
    await waitFor(() => expect(mantenimientoApi.actualizarUsuario).toHaveBeenCalledWith('u-luis', { roles: [] }));
  });

  it('en Editar «Guardar» guarda solo los datos generales y vuelve al listado con el aviso', async () => {
    pintar();
    fireEvent.click(await screen.findByRole('button', { name: 'Editar a Ana Mora' }));
    expect(await screen.findByRole('heading', { name: 'Ana Mora' })).toBeInTheDocument();
    expect(screen.queryByRole('table', { name: 'Usuarios' })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mantenimientoApi.actualizarUsuario).toHaveBeenCalledWith('u-ana', { nombre: 'Ana Mora', activo: true }));
    expect(await screen.findByText('Cambios de «Ana Mora» guardados.')).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'Usuarios' })).toBeInTheDocument();
  });

  it('en Crear todo se guarda al presionar Guardar, roles incluidos', async () => {
    sesion.autenticacion = 'local';
    pintar();
    fireEvent.click(await screen.findByRole('button', { name: 'Crear' }));
    fireEvent.change(await screen.findByRole('textbox', { name: /^Nombre \*?$/ }), { target: { value: 'Ana Mora' } });
    fireEvent.change(screen.getByRole('textbox', { name: /^Usuario/ }), { target: { value: 'ana.mora' } });
    fireEvent.change(screen.getByLabelText(/^Contraseña/), { target: { value: 'clave-segura' } });
    fireEvent.click(screen.getByRole('tab', { name: /Roles/ }));
    fireEvent.click(await screen.findByRole('checkbox', { name: 'Asignar Product Owner' }));
    expect(mantenimientoApi.actualizarUsuario).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }));
    await waitFor(() => expect(mantenimientoApi.crearUsuario).toHaveBeenCalledWith({
      usuario: 'ana.mora', nombre: 'Ana Mora', clave: 'clave-segura', roles: ['rol-po'],
    }));
    expect(await screen.findByText('Usuario «Ana Mora» creado.')).toBeInTheDocument();
  });
});
