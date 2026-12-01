// Registro de intervenciones humanas del flujo (patrón Strategy): tipo que manda el backend → formulario.
// Cuando un agente nuevo necesita que una persona decida algo, se agrega aquí una entrada con:
//   titulo        → encabezado del formulario
//   Campos        → componente con los campos (recibe interrupt, valor y cambiar)
//   construir     → arma la respuesta para el backend o devuelve { error }
//   borrador      → si se pueden guardar las respuestas sin enviar
//   accion        → acción que hace falta para responder (o, por opción, el tercer valor de la lista)
// Ver docs/arquitectura.md y la skill «agregar-agente».
import React from 'react';
import { AreaTextoComponent } from '../components/Comun/AreaTextoComponent';
import { ACCION } from '../config/acciones';

// [valor, etiqueta, acción que hace falta]. Solo se muestran las opciones que la persona tiene permitidas.
export const OPCION_PO = [
  ['aprobar', 'Aprobar HU', ACCION.HISTORIA_APROBAR],
  ['devolver_analista', 'Devolver a Analista', ACCION.HISTORIA_DEVOLVER],
  ['devolver_redactor', 'Devolver a Redactor', ACCION.HISTORIA_DEVOLVER],
  ['devolver_asesor', 'Devolver a Asesor', ACCION.HISTORIA_DEVOLVER],
  // «Detener flujo» se quitó: hacía lo mismo que rechazar. Para dejarla para después no hace falta nada: el
  // avance se guarda solo y se retoma desde Historias de usuario › En proceso.
  ['rechazar', 'Rechazar HU', ACCION.HISTORIA_RECHAZAR],
];

// Escalado por baja confianza: decide quien lleva la historia (quien la crea, el PO o quien decide el cambio).
export const ACCION_CONFIANZA = [ACCION.HISTORIA_CREAR, ACCION.HISTORIA_APROBAR, ACCION.CAMBIO_DECIDIR];
export const OPCION_CONFIANZA = [
  ['continuar', 'Continuar con lo que hizo el agente', ACCION_CONFIANZA],
  ['repetir', 'Repetir el paso del agente', ACCION_CONFIANZA],
  ['manual', 'Detener y terminar la historia en modo manual', ACCION_CONFIANZA],
];

const porcentaje = (valor) => `${Math.round((Number(valor) || 0) * 100)} %`;

/** Las alertas de baja confianza de un agente: quién, cuánta confianza, contra qué umbral y por qué. */
export const AlertaConfianzaComponent = ({ lista = [], titulo = 'Un agente tiene baja confianza' }) => (lista.length ? (
  <div className="workflow-human-form__confianza" role="note" aria-label="Baja confianza">
    <strong>{titulo}</strong>
    <ul>
      {lista.map((alerta) => (
        <li key={alerta.agente}>
          <span>{alerta.nombre}: confianza de {porcentaje(alerta.confianza)} (se pide al menos {porcentaje(alerta.umbral)}).</span>
          {' '}<span>Motivo: {alerta.motivo}</span>
        </li>
      ))}
    </ul>
  </div>
) : null);

// El requerimiento no corresponde al sistema: lo cierra (o confirma que sigue) quien puede rechazar una historia.
export const OPCION_ALCANCE = [
  ['cerrar', 'Cerrar la solicitud: no corresponde al sistema', ACCION.HISTORIA_RECHAZAR],
  ['continuar', 'Sí corresponde: que el Analista lo analice', ACCION.HISTORIA_RECHAZAR],
];

export const OPCION_CAMBIO = [
  ['aplicar', 'Aceptar recomendación', ACCION.CAMBIO_DECIDIR],
  ['rechazar', 'Rechazar solicitud', ACCION.CAMBIO_DECIDIR],
  ['devolver', 'Devolver para revisión', ACCION.CAMBIO_DECIDIR],
];

// Opciones que la persona puede elegir según sus acciones.
export const opcionesPermitidas = (lista, puede = () => true) => lista.filter(([, , accion]) => puede(accion));

const listaPregunta = (interrupt) => interrupt.payload?.questions ?? [];

// Preguntas que Negocio responde con texto. Cada una trae su origen: el Analista o el Asesor Técnico.
const ES_DEL_ASESOR = (question) => question.origen === 'asesor_tecnico';

const CamposPregunta = ({ interrupt, lista, valor, cambiar }) => (
  lista.map((question) => (
    <AreaTextoComponent
      key={question.question_id}
      id={`${ES_DEL_ASESOR(question) ? 'workflow-decision' : 'workflow-answer'}-${question.question_id}`}
      label={question.pregunta}
      required
      rows={2}
      maxLength={interrupt.payload?.max_answer_chars ?? 1000}
      value={valor.answers[question.question_id] ?? ''}
      onChange={(event) => cambiar({ answers: { ...valor.answers, [question.question_id]: event.target.value } })}
    />
  ))
);

const construirRespuesta = (mensajeFaltante) => (interrupt, valor) => {
  const questions = listaPregunta(interrupt);
  if (questions.some((question) => !String(valor.answers[question.question_id] ?? '').trim())) {
    return { error: mensajeFaltante };
  }
  const total = questions.reduce(
    (suma, question) => suma + String(valor.answers[question.question_id] ?? '').length + question.question_id.length + 4, 0,
  );
  if (total > (interrupt.payload?.max_total_chars ?? 6000)) {
    return { error: 'Las respuestas superan el límite total permitido. Resúmalas antes de continuar.' };
  }
  return {
    response: { answers: questions.map(({ question_id }) => ({ question_id, answer: String(valor.answers[question_id]).trim() })) },
  };
};

// Una sola ronda para Negocio: primero las preguntas del Analista y después las decisiones del Asesor.
const CamposRespuestaNegocio = ({ interrupt, valor, cambiar }) => {
  const listaAnalista = listaPregunta(interrupt).filter((question) => !ES_DEL_ASESOR(question));
  const listaAsesor = listaPregunta(interrupt).filter(ES_DEL_ASESOR);
  const separar = listaAnalista.length > 0 && listaAsesor.length > 0;
  return (
    <>
      {separar && <h4>Preguntas del Analista</h4>}
      <CamposPregunta interrupt={interrupt} lista={listaAnalista} valor={valor} cambiar={cambiar} />
      {listaAsesor.length > 0 && (
        <>
          <h4>Decisiones sobre el impacto en otros módulos (Asesor Técnico)</h4>
          <CamposPregunta interrupt={interrupt} lista={listaAsesor} valor={valor} cambiar={cambiar} />
        </>
      )}
    </>
  );
};

const SelectorDecision = ({ id, lista, valor, cambiar, puede }) => (
  <>
    <label htmlFor={id}>Decisión</label>
    <select id={id} className="select" required value={valor.decision} onChange={(event) => cambiar({ decision: event.target.value })}>
      <option value="">Seleccione una decisión</option>
      {opcionesPermitidas(lista, puede).map(([opcion, etiqueta]) => <option key={opcion} value={opcion}>{etiqueta}</option>)}
    </select>
  </>
);

const Motivo = ({ id, valor, cambiar }) => (
  <AreaTextoComponent id={id} label="Motivo de devolución" required rows={3} value={valor.reason} onChange={(event) => cambiar({ reason: event.target.value })} />
);

const conMotivo = (valor) => (valor.reason.trim() ? { reason: valor.reason.trim() } : {});
const etiquetaDe = (lista, decision) => lista.find(([opcion]) => opcion === decision)?.[1] ?? 'Confirmar decisión';

export const registroInterrupcion = Object.freeze({
  fuera_de_alcance: {
    opciones: OPCION_ALCANCE,
    titulo: 'El requerimiento no corresponde al sistema',
    descripcion: 'El Analista no redactó preguntas ni una historia: primero hay que decidir si esta solicitud es de este sistema.',
    Campos: ({ interrupt, valor, cambiar, puede }) => (
      <>
        {interrupt.payload?.motivo_fuera_de_alcance && (
          <div className="workflow-human-form__confianza" role="note" aria-label="Motivo del Analista">
            <strong>Motivo del Analista</strong>
            <p>{interrupt.payload.motivo_fuera_de_alcance}</p>
          </div>
        )}
        <AlertaConfianzaComponent lista={interrupt.payload?.alerta_confianza ?? []} />
        <SelectorDecision id="workflow-alcance-decision" lista={OPCION_ALCANCE} valor={valor} cambiar={cambiar} puede={puede} />
      </>
    ),
    construir: (_interrupt, valor) => {
      if (!valor.decision) return { error: 'Seleccione si la solicitud se cierra o sigue.' };
      return {
        confirmar: `¿Confirma “${etiquetaDe(OPCION_ALCANCE, valor.decision)}”?`,
        response: { decision: valor.decision },
      };
    },
  },
  baja_confianza: {
    opciones: OPCION_CONFIANZA,
    titulo: 'Un agente no está seguro: decida cómo seguir',
    descripcion: 'El agente prefirió avisar en lugar de inventar. Revise el motivo y decida antes de que el flujo continúe.',
    Campos: ({ interrupt, valor, cambiar, puede }) => (
      <>
        <AlertaConfianzaComponent lista={interrupt.payload?.alerta_confianza ?? []} titulo="Motivo del agente" />
        <SelectorDecision id="workflow-confianza-decision" lista={OPCION_CONFIANZA} valor={valor} cambiar={cambiar} puede={puede} />
      </>
    ),
    construir: (_interrupt, valor) => {
      if (!valor.decision) return { error: 'Seleccione cómo seguir.' };
      return {
        confirmar: `¿Confirma “${etiquetaDe(OPCION_CONFIANZA, valor.decision)}”?`,
        response: { decision: valor.decision },
      };
    },
  },
  business_answers: {
    accion: ACCION.HISTORIA_RESPONDER_NEGOCIO,
    titulo: 'Respuestas de Negocio',
    descripcion: 'El Analista y el Asesor Técnico esperan estas respuestas antes de redactar la historia.',
    Campos: ({ interrupt, valor, cambiar }) => (
      <>
        <CamposRespuestaNegocio interrupt={interrupt} valor={valor} cambiar={cambiar} />
        <p>Máximo {interrupt.payload?.max_answer_chars ?? 1000} caracteres por respuesta y {interrupt.payload?.max_total_chars ?? 6000} en total.</p>
      </>
    ),
    construir: construirRespuesta('Responda todas las preguntas pendientes antes de reanudar.'),
    borrador: true,
  },
  po_approval: {
    opciones: OPCION_PO,
    titulo: 'Decisión explícita del Product Owner',
    Campos: ({ valor, cambiar, puede }) => (
      <>
        <SelectorDecision id="workflow-po-decision" lista={OPCION_PO} valor={valor} cambiar={cambiar} puede={puede} />
        {valor.decision.startsWith('devolver_') && <Motivo id="workflow-po-reason" valor={valor} cambiar={cambiar} />}
      </>
    ),
    construir: (_interrupt, valor) => {
      if (!valor.decision) return { error: 'Seleccione una decisión.' };
      if (valor.decision.startsWith('devolver_') && !valor.reason.trim()) return { error: 'Indique un motivo para devolver la HU.' };
      return {
        confirmar: `¿Confirma “${etiquetaDe(OPCION_PO, valor.decision)}”?`,
        response: { decision: valor.decision, ...conMotivo(valor) },
      };
    },
  },
  change_decision: {
    opciones: OPCION_CAMBIO,
    titulo: 'Decisión sobre la solicitud de cambio',
    Campos: ({ interrupt, valor, cambiar, puede }) => (
      <>
        <SelectorDecision id="workflow-change-decision" lista={OPCION_CAMBIO} valor={valor} cambiar={cambiar} puede={puede} />
        {valor.decision === 'devolver' && <Motivo id="workflow-change-reason" valor={valor} cambiar={cambiar} />}
        {valor.decision === 'aplicar' && (interrupt.payload?.change_recommendation?.lessons_proposed ?? []).map((lesson, index) => (
          <div className="workflow-human-form__lesson" key={`${lesson.category}-${index}`}>
            <p><strong>Lección propuesta:</strong> {lesson.suggested_question}</p>
            <label htmlFor={`workflow-lesson-${index}`}>Decisión sobre la lección</label>
            <select
              id={`workflow-lesson-${index}`}
              className="select"
              value={valor.lessonDecisions[index] ?? ''}
              onChange={(event) => cambiar({ lessonDecisions: { ...valor.lessonDecisions, [index]: event.target.value } })}
            >
              <option value="">Dejar como propuesta</option>
              <option value="aprobar">Aprobar lección</option>
              <option value="rechazar">Rechazar lección</option>
            </select>
          </div>
        ))}
      </>
    ),
    construir: (interrupt, valor) => {
      if (!valor.decision) return { error: 'Seleccione una decisión.' };
      if (valor.decision === 'devolver' && !valor.reason.trim()) return { error: 'Indique un motivo para devolver la solicitud.' };
      const lessonDecisions = (interrupt.payload?.change_recommendation?.lessons_proposed ?? [])
        .flatMap((_, index) => (valor.lessonDecisions[index] ? [{ index, decision: valor.lessonDecisions[index] }] : []));
      return {
        confirmar: `¿Confirma “${etiquetaDe(OPCION_CAMBIO, valor.decision)}”?`,
        response: {
          decision: valor.decision,
          ...conMotivo(valor),
          ...(valor.decision === 'aplicar' ? { lesson_decisions: lessonDecisions } : {}),
        },
      };
    },
  },
});

// La persona puede responder esta intervención si tiene la acción del tipo o al menos una de sus opciones.
export const puedeResponder = (tipo, puede = () => true) => (tipo.opciones
  ? opcionesPermitidas(tipo.opciones, puede).length > 0
  : puede(tipo.accion));

export const textoDe = (campo, interrupt) => (typeof campo === 'function' ? campo(interrupt) : campo);
