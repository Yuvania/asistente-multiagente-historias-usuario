import { describe, expect, it } from 'vitest';
import { estadoSistema, textoFuente, textoRevision, textoRevisionAutomatica, validarRepositorio } from '../formatoSistema';

describe('formato de la pantalla Sistemas', () => {
  it('resume las fuentes en singular o plural', () => {
    expect(textoFuente({ glosario: { total: 39 }, regla: { total: 1 } })).toBe('39 términos · 1 regla');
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

  it('la revisión automática dice la última, la próxima y cada cuántos días', () => {
    expect(textoRevisionAutomatica({ revisado_en: '2026-12-02T10:00:00+00:00', proxima_revision: '2026-12-17T10:00:00+00:00', revision_dia: 15 }))
      .toMatch(/^Última: 2 dic.* · próxima: 17 dic.*\(cada 15 días\)\.$/);
    expect(textoRevisionAutomatica({ revision_dia: 1 })).toBe('Pendiente: se hará en las próximas horas (cada 1 día).');
    expect(textoRevisionAutomatica({ revisado_en: '2026-12-02T10:00:00+00:00', proxima_revision: '2026-12-02T22:00:00+00:00', revision_dia: 0.5 }))
      .toMatch(/cada 0,5 días/);
  });

  it('valida el repositorio como el servidor: https, sin clave ni parámetros', () => {
    expect(validarRepositorio('https://dev.azure.com/org/proyecto/_git/sistema')).toBe('');
    expect(validarRepositorio('http://github.com/org/x.git')).toMatch(/https/);
    expect(validarRepositorio('https://usuario:clave@github.com/org/x.git')).toMatch(/una clave/);
    expect(validarRepositorio('https://org@dev.azure.com/org/proyecto/_git/restaurante')).toBe('');
    expect(validarRepositorio('https://github.com/org/x.git?token=1')).toMatch(/parámetros/);
    expect(validarRepositorio('')).toMatch(/Indique/);
  });
});
