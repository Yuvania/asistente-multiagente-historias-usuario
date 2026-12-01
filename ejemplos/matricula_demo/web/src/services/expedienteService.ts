import { listaHistorial, listaMateria, matriculaActual } from '@/data/dato'
import { CREDITO_PLAN } from '@/models/regla'
import { buscarCurso, buscarMateria, creditoCurso } from '@/services/catalogoService'
import { materiaAprobada } from '@/services/matriculaService'
import { estadoNota } from '@/services/notaService'

/** Promedio ponderado por créditos de las materias cerradas, con un decimal. */
export function promedioPonderado(carne: string): number | null {
  let suma = 0
  let credito = 0
  listaHistorial
    .filter((registro) => registro.carne === carne)
    .forEach((registro) => {
      const curso = buscarCurso(registro.idCurso)
      if (!curso) return
      const peso = creditoCurso(curso)
      suma += registro.notaFinal * peso
      credito += peso
    })
  return credito === 0 ? null : Math.round((suma / credito) * 10) / 10
}

export function creditoAprobado(carne: string): number {
  return materiaAprobada(carne).reduce((suma, codigo) => suma + (buscarMateria(codigo)?.creditos ?? 0), 0)
}

export function creditoMatriculado(carne: string): number {
  return (matriculaActual[carne] ?? [])
    .map((id) => buscarCurso(id))
    .reduce((suma, curso) => suma + (curso ? creditoCurso(curso) : 0), 0)
}

export function avanceCarrera(carne: string): number {
  return Math.round((creditoAprobado(carne) / CREDITO_PLAN) * 100)
}

/** Historial agrupado por período, del más reciente al más antiguo. */
export function historialPorPeriodo(carne: string) {
  const mapa = new Map<string, { idCurso: string; notaFinal: number; estado: string }[]>()
  listaHistorial
    .filter((registro) => registro.carne === carne)
    .forEach((registro) => {
      const lista = mapa.get(registro.periodo) ?? []
      lista.push({ idCurso: registro.idCurso, notaFinal: registro.notaFinal, estado: estadoNota(registro.notaFinal) })
      mapa.set(registro.periodo, lista)
    })
  return [...mapa.entries()].map(([periodo, listaRegistro]) => ({ periodo, listaRegistro }))
}

/** Materias que aún no aprobó ni está cursando, indicando si su requisito ya está aprobado. */
export function proximaMateria(carne: string) {
  const aprobada = materiaAprobada(carne)
  const cursando = (matriculaActual[carne] ?? []).map((id) => buscarCurso(id)?.codigoMateria)
  return listaMateria
    .filter((materia) => !aprobada.includes(materia.codigo) && !cursando.includes(materia.codigo))
    .map((materia) => ({
      ...materia,
      habilitada: !materia.requisito || aprobada.includes(materia.requisito),
    }))
}
