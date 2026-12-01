/** Reglas de negocio del sistema de matrícula. Cambiar un valor aquí afecta a todas las pantallas que lo usan. */

export const PERIODO_ACTUAL = 'I Cuatrimestre 2027'
export const FECHA_CIERRE_MATRICULA = '20/02/2027'

/** Máximo de créditos que un estudiante puede matricular en un período. */
export const MAXIMO_CREDITO_PERIODO = 18

/** Edad mínima para registrar a un estudiante. */
export const EDAD_MINIMA = 16

/** Cantidad exacta de dígitos del teléfono. */
export const DIGITO_TELEFONO = 8

/** Peso de cada evaluación en la nota final (suman 1). */
export const PESO_NOTA = { parcial1: 0.3, parcial2: 0.3, proyecto: 0.4 } as const

/** Nota mínima para aprobar y para tener derecho a examen de ampliación. */
export const NOTA_APROBACION = 70
export const NOTA_AMPLIACION = 60

/** Créditos totales del plan de estudios de cada carrera. */
export const CREDITO_PLAN = 120
