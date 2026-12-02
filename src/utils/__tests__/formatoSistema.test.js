import { describe, expect, it } from 'vitest';
import { estadoSistema, textoFuente, textoRevision, validarRepositorio } from '../formatoSistema';

describe('formato de la pantalla Sistemas', () => {
  it('resume las fuentes en singular o plural', () => {
    expect(textoFuente({ glosario: { total: 39 }, regla: { total: 1 }, modulo: { total: 0 } })).toBe('39 términos · 1 regla');
    expect(textoFuente({})).toBe('Sin fuentes');
  });

  it('el sistema queda activo sin aprobación', () => {
    expect(estadoSistema({ aparece_en_hu: true }).texto).toBe('Activo');
    expect(estadoSistema({}).texto).toBe('Activo');
    expect(estadoSistema({ aparece_en_hu: false }).texto).toBe('Inactivo');
  });

  it('resume la revisión del código y aclara que lo manual no se tocó', () => {
    expect(textoRevision({ nuevas: 3, actualizadas: 1, quitadas: 0 })).toMatch(/^3 nuevas · 1 actualizada\. Lo que usted/);
    expect(textoRevision({})).toMatch(/^No hubo cambios/);
  });

  it('valida el repositorio como el servidor: https, sin clave ni parámetros', () => {
    expect(validarRepositorio('https://dev.azure.com/org/proyecto/_git/sistema')).toBe('');
    expect(validarRepositorio('http://github.com/org/x.git')).toMatch(/https/);
    expect(validarRepositorio('https://usuario:clave@github.com/org/x.git')).toMatch(/usuario ni clave/);
    expect(validarRepositorio('https://github.com/org/x.git?token=1')).toMatch(/parámetros/);
    expect(validarRepositorio('')).toMatch(/Indique/);
  });
});
