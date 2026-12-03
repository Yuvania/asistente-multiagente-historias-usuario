import React from 'react';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { TablaPaginadaComponent, ventanaPagina } from '../TablaPaginadaComponent';
import { filtrarHistoria, fechaCorta, listaAnio } from '../../../utils/paginacionHistoria';

describe('TablaPaginadaComponent', () => {
  it('muestra cinco números alrededor de la página actual', () => {
    expect(ventanaPagina(1, 3)).toEqual([1, 2, 3]);
    expect(ventanaPagina(1, 29)).toEqual([1, 2, 3, 4, 5]);
    expect(ventanaPagina(10, 29)).toEqual([8, 9, 10, 11, 12]);
    expect(ventanaPagina(29, 29)).toEqual([25, 26, 27, 28, 29]);
  });

  it('pinta las columnas, el resumen y avisa el cambio de página y de cantidad', async () => {
    const user = userEvent.setup();
    const onCambiarPagina = vi.fn();
    const onCambiarCantidad = vi.fn();
    render(
      <TablaPaginadaComponent
        etiqueta="Roles"
        columnas={[{ titulo: 'Nombre', clave: 'nombre' }, { titulo: 'Largo', render: (r) => r.nombre.length }]}
        registros={[{ id: '1', nombre: 'Consulta' }]}
        paginaInfo={{ paginaActual: 2, cantidadPorPagina: 10, cantidadPaginas: 3, total: 21 }}
        onCambiarPagina={onCambiarPagina}
        onCambiarCantidad={onCambiarCantidad}
      />,
    );
    const tabla = screen.getByRole('table', { name: 'Roles' });
    expect(within(tabla).getByText('Consulta')).toBeInTheDocument();
    expect(within(tabla).getByText('8')).toBeInTheDocument();
    expect(screen.getByText('Mostrando 11–20 de 21 · Página 2 de 3')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Página 2' })).toHaveAttribute('aria-current', 'page');

    await user.click(screen.getByRole('button', { name: 'Página siguiente' }));
    expect(onCambiarPagina).toHaveBeenCalledWith(3);
    await user.click(screen.getByRole('button', { name: 'Primera página' }));
    expect(onCambiarPagina).toHaveBeenCalledWith(1);
    await user.selectOptions(screen.getByRole('combobox'), '25');
    expect(onCambiarCantidad).toHaveBeenCalledWith(25);
  });

  it('sin registros muestra el mensaje y deshabilita el paginador', () => {
    render(<TablaPaginadaComponent etiqueta="Sistemas" columnas={[{ titulo: 'Sistema', clave: 'nombre' }]} registros={[]} mensajeVacio="Nada por aquí." />);
    expect(screen.getByText('Nada por aquí.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Página siguiente' })).toBeDisabled();
  });
});

describe('filtros del listado de historias (sin backend)', () => {
  const lista = [
    { id: '1', number: 'HU-MAT-EST-001', title: 'Teléfono opcional', status: 'aprobada', system: 'Matrícula Demo', createdAt: '2026-11-30',
      documentos: { firmada: false, adendas: 0, otros: 1 } },
    { id: '2', number: 'HU-BIB-PRE-001', title: 'Renovar préstamo', status: 'borrador', system: 'Biblioteca Demo', createdAt: '2025-03-01',
      documentos: { firmada: true, adendas: 1 } },
  ];

  it('filtra por código, título, sistema, año y estado visible', () => {
    expect(filtrarHistoria(lista, { codigo: 'est' }).map((h) => h.id)).toEqual(['1']);
    expect(filtrarHistoria(lista, { titulo: 'TELEFONO' }).map((h) => h.id)).toEqual(['1']);
    expect(filtrarHistoria(lista, { sistema: 'biblioteca demo' }).map((h) => h.id)).toEqual(['2']);
    expect(filtrarHistoria(lista, { anio: '2025' }).map((h) => h.id)).toEqual(['2']);
    expect(filtrarHistoria(lista, { estado: 'firmada' }).map((h) => h.id)).toEqual(['2']);
    expect(filtrarHistoria(lista, { documento: 'con_adenda' }).map((h) => h.id)).toEqual(['2']);
    expect(filtrarHistoria(lista, { documento: 'con_otro' }).map((h) => h.id)).toEqual(['1']);
    expect(filtrarHistoria(lista, { estado: 'firmada', documento: 'con_otro' })).toEqual([]);
    expect(listaAnio(lista)).toEqual([2026, 2025]);
    expect(fechaCorta('2026-11-30')).toBe('30/11/2026');
  });
});
