import { describe, expect, it } from 'vitest';
import { OPCION_AREA_SOLICITANTE, armarOpcion } from '../catalogos';

const LISTA_SISTEMA = ['Matrícula Demo', 'Biblioteca Demo'];

describe('listas de los selectores', () => {
  it('tienen al menos cinco áreas sin repetir', () => {
    expect(OPCION_AREA_SOLICITANTE.length).toBeGreaterThanOrEqual(5);
    expect(new Set(OPCION_AREA_SOLICITANTE).size).toBe(OPCION_AREA_SOLICITANTE.length);
  });

  it('empiezan con una opción vacía y no ofrecen "Otro"', () => {
    const opcion = armarOpcion(LISTA_SISTEMA, '', 'Seleccione un sistema');
    expect(opcion[0]).toEqual({ value: '', label: 'Seleccione un sistema' });
    expect(opcion.map((item) => item.label.toLowerCase())).not.toContain('otro');
  });

  it('conserva un valor guardado que ya no está en la lista para no perderlo al editar', () => {
    const opcion = armarOpcion(LISTA_SISTEMA, 'Sistema anterior', 'Seleccione un sistema');
    expect(opcion.at(-1)).toEqual({ value: 'Sistema anterior', label: 'Sistema anterior' });
  });
});
