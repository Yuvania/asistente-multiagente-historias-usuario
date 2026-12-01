import { listaEstudiante, listaHistorial } from '@/data/dato'
import type { Curso } from '@/models/modelo'
import { MAXIMO_CREDITO_PERIODO } from '@/models/regla'
import { buscarCurso, buscarMateria, creditoCurso } from '@/services/catalogoService'
import { estadoNota } from '@/services/notaService'

/** Códigos de las materias que el estudiante ya aprobó en períodos anteriores. */
export function materiaAprobada(carne: string): string[] {
  return listaHistorial
    .filter((registro) => registro.carne === carne && estadoNota(registro.notaFinal) === 'Aprobado')
    .map((registro) => buscarCurso(registro.idCurso)?.codigoMateria)
    .filter((codigo): codigo is string => Boolean(codigo))
}

export type MotivoBloqueo = 'Ya aprobada' | 'Sin cupo' | `Requiere ${string}` | null

/** Indica si un curso no se puede elegir para este estudiante, y por qué. */
export function motivoBloqueo(curso: Curso, carne: string): MotivoBloqueo {
  const aprobada = materiaAprobada(carne)
  if (aprobada.includes(curso.codigoMateria)) return 'Ya aprobada'
  const requisito = buscarMateria(curso.codigoMateria)?.requisito
  if (requisito && !aprobada.includes(requisito)) return `Requiere ${requisito}`
  if (curso.matriculado >= curso.cupo) return 'Sin cupo'
  return null
}

export interface Validacion {
  cumple: boolean
  texto: string
}

/** Reglas que debe cumplir la matrícula completa antes de confirmarla. */
export function validarMatricula(carne: string, listaCursoElegido: Curso[]): Validacion[] {
  const estudiante = listaEstudiante.find((item) => item.carne === carne)
  const credito = listaCursoElegido.reduce((suma, curso) => suma + creditoCurso(curso), 0)

  const listaChoque: string[] = []
  listaCursoElegido.forEach((cursoA, indice) => {
    listaCursoElegido.slice(indice + 1).forEach((cursoB) => {
      if (cursoA.listaBloque.some((bloque) => cursoB.listaBloque.includes(bloque))) {
        listaChoque.push(`${cursoA.codigoMateria} y ${cursoB.codigoMateria}`)
      }
    })
  })
  const listaRepetida = listaCursoElegido
    .filter((curso, indice) => listaCursoElegido.findIndex((otro) => otro.codigoMateria === curso.codigoMateria) !== indice)
    .map((curso) => curso.codigoMateria)
  const listaBloqueada = listaCursoElegido.filter((curso) => motivoBloqueo(curso, carne) !== null)

  return [
    estudiante?.estado === 'Activo'
      ? { cumple: true, texto: 'Estudiante activo' }
      : { cumple: false, texto: `El estudiante está ${estudiante?.estado.toLowerCase() ?? 'sin registro'}` },
    listaBloqueada.length === 0
      ? { cumple: true, texto: 'Requisitos y cupo en los cursos elegidos' }
      : { cumple: false, texto: `No se puede matricular: ${listaBloqueada.map((curso) => curso.id).join(', ')}` },
    credito <= MAXIMO_CREDITO_PERIODO
      ? { cumple: true, texto: `No supera ${MAXIMO_CREDITO_PERIODO} créditos` }
      : { cumple: false, texto: `Supera el máximo de ${MAXIMO_CREDITO_PERIODO} créditos` },
    listaChoque.length === 0
      ? { cumple: true, texto: 'Sin choque de horario' }
      : { cumple: false, texto: `Choque de horario: ${listaChoque.join(', ')}` },
    listaRepetida.length === 0
      ? { cumple: true, texto: 'Un solo grupo por materia' }
      : { cumple: false, texto: `Dos grupos de ${listaRepetida.join(', ')}` },
  ]
}

export function totalCredito(listaCursoElegido: Curso[]): number {
  return listaCursoElegido.reduce((suma, curso) => suma + creditoCurso(curso), 0)
}
