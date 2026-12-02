import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { CargandoComponent } from '../CargandoComponent';

describe('CargandoComponent', () => {
  it('anuncia la carga con el anillo de la marca', () => {
    render(<CargandoComponent texto="Cargando la historia" />);
    const estado = screen.getByRole('status');
    expect(estado).toHaveTextContent('Cargando la historia');
    expect(estado.querySelector('.cargando__anillo')).not.toBeNull();
  });

  it('en pantalla completa solo muestra el anillo y deja el texto para lectores de pantalla', () => {
    render(<CargandoComponent pantallaCompleta />);
    const estado = screen.getByRole('status');
    expect(estado).toHaveClass('cargando--pantalla');
    expect(screen.getByText('Cargando')).toHaveClass('sr-only');
  });
});
