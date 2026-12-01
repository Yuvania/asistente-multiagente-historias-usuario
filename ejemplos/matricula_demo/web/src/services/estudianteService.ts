import type { Estudiante } from '@/models/modelo'
import { DIGITO_TELEFONO, EDAD_MINIMA } from '@/models/regla'

const PATRON_CORREO = /^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i
const PATRON_FECHA = /^(\d{2})\/(\d{2})\/(\d{4})$/

/** Convierte "dd/mm/aaaa" en fecha; null si el texto no tiene ese formato o la fecha no existe. */
export function leerFecha(texto: string): Date | null {
  const coincidencia = PATRON_FECHA.exec(texto.trim())
  if (!coincidencia) return null
  const [, dia, mes, anio] = coincidencia.map(Number)
  const fecha = new Date(anio, mes - 1, dia)
  return fecha.getMonth() === mes - 1 ? fecha : null
}

export function calcularEdad(nacimiento: Date, referencia: Date): number {
  const cumplio =
    referencia.getMonth() > nacimiento.getMonth() ||
    (referencia.getMonth() === nacimiento.getMonth() && referencia.getDate() >= nacimiento.getDate())
  return referencia.getFullYear() - nacimiento.getFullYear() - (cumplio ? 0 : 1)
}

/** Muestra el teléfono como 8812-3456. */
export function formatearTelefono(telefono: string): string {
  return telefono.length === DIGITO_TELEFONO ? `${telefono.slice(0, 4)}-${telefono.slice(4)}` : telefono
}

export type DatoEstudiante = Pick<Estudiante, 'nombre' | 'correo' | 'telefono' | 'fechaNacimiento' | 'carrera'>

/** Valida el formulario «Nuevo estudiante». Devuelve un mensaje por campo con error. */
export function validarEstudiante(dato: DatoEstudiante, referencia: Date = new Date()): Partial<Record<keyof DatoEstudiante, string>> {
  const error: Partial<Record<keyof DatoEstudiante, string>> = {}
  if (!dato.nombre.trim()) error.nombre = 'El nombre es obligatorio.'
  if (!PATRON_CORREO.test(dato.correo.trim())) error.correo = 'El correo electrónico no tiene un formato válido.'
  const soloDigito = dato.telefono.replace(/\D/g, '')
  if (soloDigito.length !== DIGITO_TELEFONO) error.telefono = `Debe tener ${DIGITO_TELEFONO} dígitos.`
  const nacimiento = leerFecha(dato.fechaNacimiento)
  if (!nacimiento) error.fechaNacimiento = 'Use el formato dd/mm/aaaa.'
  else if (calcularEdad(nacimiento, referencia) < EDAD_MINIMA) error.fechaNacimiento = `Debe tener al menos ${EDAD_MINIMA} años.`
  if (!dato.carrera) error.carrera = 'Seleccione una carrera.'
  return error
}
