import { describe, expect, it } from 'vitest';
import { estadoSistema, textoFuente, validarRepositorio } from '../formatoSistema';

describe('formato de la pantalla Sistemas', () => {
  it('resume las fuentes aprobadas en singular o plural', () => {
    expect(textoFuente({ glosario: { aprobadas: 39 }, regla: { aprobadas: 1 }, modulo: { aprobadas: 0 } })).toBe('39 términos · 1 regla');
    expect(textoFuente({})).toBe('Sin fuentes aprobadas');
  });

  it('el estado dice si el sistema aparece al crear una HU', () => {
    expect(estadoSistema({ aparece_en_hu: true }).texto).toBe('Activo');
    expect(estadoSistema({ aparece_en_hu: false, resumen: { regla: { total: 3 } } }).texto).toBe('Fuentes por revisar');
    expect(estadoSistema({ aparece_en_hu: false, resumen: {} }).texto).toBe('Sin fuentes');
  });

  it('valida el repositorio como el servidor: https, sin clave ni parámetros', () => {
    expect(validarRepositorio('https://dev.azure.com/org/proyecto/_git/sistema')).toBe('');
    expect(validarRepositorio('http://github.com/org/x.git')).toMatch(/https/);
    expect(validarRepositorio('https://usuario:clave@github.com/org/x.git')).toMatch(/usuario ni clave/);
    expect(validarRepositorio('https://github.com/org/x.git?token=1')).toMatch(/parámetros/);
    expect(validarRepositorio('')).toMatch(/Indique/);
  });
});
