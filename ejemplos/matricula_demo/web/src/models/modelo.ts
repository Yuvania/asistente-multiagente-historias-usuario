/** Modelos del sistema de matrícula. Todos los datos son ficticios. */

export type EstadoEstudiante = 'Activo' | 'Inactivo' | 'Suspendido'

export interface Estudiante {
  carne: string
  nombre: string
  correo: string
  telefono: string
  /** Formato dd/mm/aaaa. */
  fechaNacimiento: string
  carrera: string
  estado: EstadoEstudiante
}

export interface Profesor {
  id: string
  nombre: string
  correo: string
  especialidad: string
}

export interface Materia {
  codigo: string
  nombre: string
  creditos: number
  /** Código de la materia que hay que tener aprobada; null si no tiene. */
  requisito: string | null
}

/** Un día y la hora de inicio de un bloque de clase, por ejemplo "L10" (lunes 10:00). */
export type Bloque = string

/** Un curso es una materia ofrecida en un período, con su grupo, profesor, horario y cupo. */
export interface Curso {
  id: string
  codigoMateria: string
  grupo: string
  idProfesor: string
  horario: string
  listaBloque: Bloque[]
  aula: string
  cupo: number
  matriculado: number
}

export type EstadoNota = 'Aprobado' | 'Ampliación' | 'Reprobado' | 'Pendiente'

/** Notas de un estudiante en un curso, de 0 a 100. null = aún no registrada. */
export interface Nota {
  carne: string
  idCurso: string
  parcial1: number | null
  parcial2: number | null
  proyecto: number | null
}

/** Materia cerrada en un período anterior. */
export interface RegistroHistorial {
  carne: string
  periodo: string
  idCurso: string
  notaFinal: number
}
