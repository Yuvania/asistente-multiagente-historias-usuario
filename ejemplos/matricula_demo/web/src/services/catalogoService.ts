import { listaCurso, listaCursoAnterior, listaMateria, listaProfesor } from '@/data/dato'
import type { Curso, Materia, Profesor } from '@/models/modelo'

export function buscarMateria(codigo: string): Materia | undefined {
  return listaMateria.find((materia) => materia.codigo === codigo)
}

export function buscarProfesor(id: string): Profesor | undefined {
  return listaProfesor.find((profesor) => profesor.id === id)
}

/** Busca un curso del período actual o de uno anterior. */
export function buscarCurso(id: string): Curso | undefined {
  return listaCurso.find((curso) => curso.id === id) ?? listaCursoAnterior.find((curso) => curso.id === id)
}

export function nombreMateria(codigo: string): string {
  return buscarMateria(codigo)?.nombre ?? codigo
}

export function nombreProfesor(id: string): string {
  return buscarProfesor(id)?.nombre ?? 'Sin asignar'
}

export function creditoCurso(curso: Curso): number {
  return buscarMateria(curso.codigoMateria)?.creditos ?? 0
}

/** Cursos abiertos en el período actual para una materia. */
export function cursoAbiertoPorMateria(codigo: string): Curso[] {
  return listaCurso.filter((curso) => curso.codigoMateria === codigo)
}

/** Cursos que dicta un profesor en el período actual. */
export function cursoPorProfesor(idProfesor: string): Curso[] {
  return listaCurso.filter((curso) => curso.idProfesor === idProfesor)
}

/** Porcentaje del cupo ocupado (0 a 100). */
export function porcentajeCupo(curso: Curso): number {
  return Math.min(100, Math.round((curso.matriculado / curso.cupo) * 100))
}
