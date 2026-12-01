import { describe, expect, it } from 'vitest';
import { puedeResponder, registroInterrupcion } from '../interrupciones';
import { ACCION } from '../../config/acciones';

// Cada tipo de intervención humana que manda el backend tiene su formulario y su respuesta.
const TIPO_BACKEND = ['business_answers', 'po_approval', 'change_decision', 'baja_confianza', 'fuera_de_alcance'];

describe('registro de intervenciones humanas', () => {
  it('cubre todos los tipos del backend con campos y respuesta', () => {
    expect(Object.keys(registroInterrupcion).sort()).toEqual([...TIPO_BACKEND].sort());
    Object.values(registroInterrupcion).forEach((tipo) => {
      expect(typeof tipo.Campos).toBe('function');
      expect(typeof tipo.construir).toBe('function');
    });
  });

  it('la aprobación del PO exige motivo al devolver y pide confirmación', () => {
    const vacio = { answers: {}, decision: '', reason: '', lessonDecisions: {} };
    const { construir } = registroInterrupcion.po_approval;
    expect(construir({}, vacio).error).toMatch(/Seleccione/);
    expect(construir({}, { ...vacio, decision: 'devolver_redactor' }).error).toMatch(/motivo/);
    expect(construir({}, { ...vacio, decision: 'aprobar' })).toMatchObject({
      response: { decision: 'aprobar' }, confirmar: expect.stringContaining('Aprobar HU'),
    });
  });

  it('baja confianza: pide elegir cómo seguir y lo decide quien lleva la historia', () => {
    const vacio = { answers: {}, decision: '', reason: '', lessonDecisions: {} };
    const tipo = registroInterrupcion.baja_confianza;
    expect(tipo.construir({}, vacio).error).toMatch(/Seleccione/);
    expect(tipo.construir({}, { ...vacio, decision: 'manual' })).toMatchObject({
      response: { decision: 'manual' }, confirmar: expect.stringContaining('modo manual'),
    });
    expect(puedeResponder(tipo, (accion) => [].concat(accion).includes(ACCION.HISTORIA_CREAR))).toBe(true);
    expect(puedeResponder(tipo, (accion) => [].concat(accion).includes(ACCION.HISTORIA_VER))).toBe(false);
  });

  it('fuera de alcance: lo decide quien puede rechazar una historia y pide confirmación', () => {
    const tipo = registroInterrupcion.fuera_de_alcance;
    const vacio = { answers: {}, decision: '', reason: '', lessonDecisions: {} };
    expect(tipo.construir({}, vacio).error).toMatch(/cierra o sigue/);
    const cerrar = tipo.construir({}, { ...vacio, decision: 'cerrar' });
    expect(cerrar.response).toEqual({ decision: 'cerrar' });
    expect(cerrar.confirmar).toMatch(/Cerrar la solicitud/);
    expect(puedeResponder(tipo, (accion) => accion === ACCION.HISTORIA_RECHAZAR)).toBe(true);
    expect(puedeResponder(tipo, (accion) => accion === ACCION.HISTORIA_CREAR)).toBe(false);
  });
});
