import type { EstadoNota, Nota } from '@/models/modelo'
import { NOTA_AMPLIACION, NOTA_APROBACION, PESO_NOTA } from '@/models/regla'

/** Una nota es válida si está entre 0 y 100. */
export function esNotaValida(valor: number | null): valor is number {
  return valor !== null && !Number.isNaN(valor) && valor >= 0 && valor <= 100
}

/**
 * Nota final = parcial 1 × 30 % + parcial 2 × 30 % + proyecto × 40 %, redondeada a entero.
 * Devuelve null mientras falte alguna de las tres notas.
 */
export function calcularNotaFinal(nota: Pick<Nota, 'parcial1' | 'parcial2' | 'proyecto'>): number | null {
  if (!esNotaValida(nota.parcial1) || !esNotaValida(nota.parcial2) || !esNotaValida(nota.proyecto)) {
    return null
  }
  const ponderada =
    nota.parcial1 * PESO_NOTA.parcial1 + nota.parcial2 * PESO_NOTA.parcial2 + nota.proyecto * PESO_NOTA.proyecto
  return Math.round(ponderada)
}

/** 70 o más: Aprobado · 60 a 69: Ampliación · menos de 60: Reprobado. */
export function estadoNota(notaFinal: number | null): EstadoNota {
  if (notaFinal === null) return 'Pendiente'
  if (notaFinal >= NOTA_APROBACION) return 'Aprobado'
  if (notaFinal >= NOTA_AMPLIACION) return 'Ampliación'
  return 'Reprobado'
}
