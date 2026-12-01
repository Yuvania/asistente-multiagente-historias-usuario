import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { AsistenteHistoriaContext } from '../AsistenteHistoriaContext';
import { PasoPreguntasComponent } from '../PasoPreguntasComponent';

const controlador = (cambio = {}) => ({
  agentReady: false,
  agentResponse: null,
  esperaDecision: false,
  formError: '',
  guardado: null,
  guardarRespuestasSinEnviar: vi.fn(),
  handleGenerateStory: vi.fn(),
  handleQuestionAnswerChange: vi.fn(),
  handleSaveDraft: vi.fn(),
  handleSendAnswers: vi.fn(),
  pendingCount: 0,
  questions: [],
  resumeWorkflowInterrupt: vi.fn(),
  setActiveStep: vi.fn(),
  unsentQuestions: [],
  workflowBusy: false,
  workflowError: '',
  workflowResponse: { status: 'interrupted', interrupt: { kind: 'low_confidence', payload: {} } },
  workflowSinSiguientePaso: false,
  ...cambio,
});

const mostrar = (valor) => render(
  <AsistenteHistoriaContext.Provider value={valor}>
    <PasoPreguntasComponent />
  </AsistenteHistoriaContext.Provider>,
);

describe('Paso 3 mientras un agente espera una decisión', () => {
  it('avisa que el flujo espera la decisión y no que terminó', () => {
    mostrar(controlador({ esperaDecision: true }));
    expect(screen.getByText('El flujo espera su decisión')).toBeInTheDocument();
    expect(screen.queryByText(/no espera respuestas de Negocio/)).not.toBeInTheDocument();
    expect(screen.queryByText(/interrupted/)).not.toBeInTheDocument();
  });

  it('muestra el estado en español cuando el flujo no tiene siguiente paso', () => {
    mostrar(controlador({ workflowSinSiguientePaso: true, workflowResponse: { status: 'interrupted' } }));
    expect(screen.getByText('Flujo en pausa')).toBeInTheDocument();
  });
});
