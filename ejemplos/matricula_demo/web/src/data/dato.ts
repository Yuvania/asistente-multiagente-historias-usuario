/**
 * Datos de ejemplo en memoria. Todos son ficticios: no representan personas reales.
 * Cuando exista la API, estas listas se reemplazan por llamadas a ella.
 */
import type { Curso, Estudiante, Materia, Nota, Profesor, RegistroHistorial } from '@/models/modelo'

export const listaEstudiante: Estudiante[] = [
  { carne: 'E-2027-0001', nombre: 'Sofía Araya Mora', correo: 'sofia.araya@demo.ed.cr', telefono: '88123456', fechaNacimiento: '14/03/2006', carrera: 'Ingeniería de Software', estado: 'Activo' },
  { carne: 'E-2027-0002', nombre: 'Mateo Jiménez Solano', correo: 'mateo.jimenez@demo.ed.cr', telefono: '87004512', fechaNacimiento: '02/09/2005', carrera: 'Ingeniería de Software', estado: 'Activo' },
  { carne: 'E-2026-0145', nombre: 'Valeria Castro Núñez', correo: 'valeria.castro@demo.ed.cr', telefono: '86327710', fechaNacimiento: '21/11/2004', carrera: 'Ciencia de Datos', estado: 'Activo' },
  { carne: 'E-2026-0098', nombre: 'Diego Herrera Quesada', correo: 'diego.herrera@demo.ed.cr', telefono: '83456621', fechaNacimiento: '07/01/2004', carrera: 'Ciberseguridad', estado: 'Suspendido' },
  { carne: 'E-2025-0310', nombre: 'Camila Vargas Brenes', correo: 'camila.vargas@demo.ed.cr', telefono: '89901234', fechaNacimiento: '30/06/2003', carrera: 'Ciencia de Datos', estado: 'Activo' },
  { carne: 'E-2025-0277', nombre: 'Sebastián Rojas Calderón', correo: 'sebastian.rojas@demo.ed.cr', telefono: '84112233', fechaNacimiento: '18/04/2003', carrera: 'Ingeniería de Software', estado: 'Inactivo' },
  { carne: 'E-2026-0201', nombre: 'Tomás Chaves Ulate', correo: 'tomas.chaves@demo.ed.cr', telefono: '85667788', fechaNacimiento: '11/12/2005', carrera: 'Ciberseguridad', estado: 'Activo' },
  { carne: 'E-2026-0188', nombre: 'Isabella Mora Campos', correo: 'isabella.mora@demo.ed.cr', telefono: '86554433', fechaNacimiento: '25/08/2005', carrera: 'Ingeniería de Software', estado: 'Activo' },
]

export const listaProfesor: Profesor[] = [
  { id: 'P-01', nombre: 'Laura Méndez', correo: 'laura.mendez@demo.ed.cr', especialidad: 'Matemática' },
  { id: 'P-02', nombre: 'Andrés Solís', correo: 'andres.solis@demo.ed.cr', especialidad: 'Programación' },
  { id: 'P-03', nombre: 'Marcela Rojas', correo: 'marcela.rojas@demo.ed.cr', especialidad: 'Bases de datos' },
  { id: 'P-04', nombre: 'Daniel Vargas', correo: 'daniel.vargas@demo.ed.cr', especialidad: 'Idiomas' },
  { id: 'P-05', nombre: 'Ricardo Alfaro', correo: 'ricardo.alfaro@demo.ed.cr', especialidad: 'Redes' },
]

export const listaMateria: Materia[] = [
  { codigo: 'MAT-101', nombre: 'Matemática I', creditos: 4, requisito: null },
  { codigo: 'PRG-101', nombre: 'Programación I', creditos: 4, requisito: null },
  { codigo: 'ING-110', nombre: 'Inglés Técnico', creditos: 3, requisito: null },
  { codigo: 'PRG-201', nombre: 'Programación II', creditos: 4, requisito: 'PRG-101' },
  { codigo: 'BDD-210', nombre: 'Bases de Datos I', creditos: 4, requisito: 'PRG-101' },
  { codigo: 'EST-220', nombre: 'Estadística', creditos: 4, requisito: 'MAT-101' },
  { codigo: 'RED-230', nombre: 'Redes I', creditos: 3, requisito: 'PRG-101' },
  { codigo: 'SEG-240', nombre: 'Seguridad Informática', creditos: 4, requisito: 'RED-230' },
  { codigo: 'BDD-310', nombre: 'Bases de Datos II', creditos: 4, requisito: 'BDD-210' },
]

/** Cursos del período actual. */
export const listaCurso: Curso[] = [
  { id: 'MAT-101-01', codigoMateria: 'MAT-101', grupo: '01', idProfesor: 'P-01', horario: 'L y Mi 8:00–9:50', listaBloque: ['L8', 'Mi8'], aula: 'A-12', cupo: 35, matriculado: 34 },
  { id: 'PRG-201-01', codigoMateria: 'PRG-201', grupo: '01', idProfesor: 'P-02', horario: 'L y Mi 10:00–11:50', listaBloque: ['L10', 'Mi10'], aula: 'Lab L-3', cupo: 30, matriculado: 22 },
  { id: 'PRG-201-02', codigoMateria: 'PRG-201', grupo: '02', idProfesor: 'P-02', horario: 'K y J 13:00–14:50', listaBloque: ['K13', 'J13'], aula: 'Lab L-3', cupo: 30, matriculado: 30 },
  { id: 'BDD-210-01', codigoMateria: 'BDD-210', grupo: '01', idProfesor: 'P-03', horario: 'L y Mi 10:00–11:50', listaBloque: ['L10', 'Mi10'], aula: 'Lab L-2', cupo: 30, matriculado: 27 },
  { id: 'EST-220-01', codigoMateria: 'EST-220', grupo: '01', idProfesor: 'P-01', horario: 'K y J 8:00–9:50', listaBloque: ['K8', 'J8'], aula: 'A-10', cupo: 30, matriculado: 18 },
  { id: 'ING-110-03', codigoMateria: 'ING-110', grupo: '03', idProfesor: 'P-04', horario: 'V 8:00–10:50', listaBloque: ['V8'], aula: 'B-04', cupo: 25, matriculado: 20 },
  { id: 'RED-230-01', codigoMateria: 'RED-230', grupo: '01', idProfesor: 'P-05', horario: 'Mi 13:00–15:50', listaBloque: ['Mi13'], aula: 'Lab L-4', cupo: 25, matriculado: 12 },
  { id: 'SEG-240-01', codigoMateria: 'SEG-240', grupo: '01', idProfesor: 'P-05', horario: 'V 13:00–16:50', listaBloque: ['V13'], aula: 'Lab L-4', cupo: 25, matriculado: 10 },
]

/** Cursos ya cerrados de períodos anteriores (para el historial). */
export const listaCursoAnterior: Curso[] = [
  { id: 'MAT-101-02', codigoMateria: 'MAT-101', grupo: '02', idProfesor: 'P-01', horario: 'K y J 10:00–11:50', listaBloque: ['K10', 'J10'], aula: 'A-12', cupo: 35, matriculado: 35 },
  { id: 'PRG-101-01', codigoMateria: 'PRG-101', grupo: '01', idProfesor: 'P-02', horario: 'L y Mi 13:00–14:50', listaBloque: ['L13', 'Mi13'], aula: 'Lab L-3', cupo: 30, matriculado: 30 },
  { id: 'ING-110-01', codigoMateria: 'ING-110', grupo: '01', idProfesor: 'P-04', horario: 'V 8:00–10:50', listaBloque: ['V8'], aula: 'B-04', cupo: 25, matriculado: 24 },
]

/** Matrículas del período actual: carné → cursos. */
export const matriculaActual: Record<string, string[]> = {
  'E-2027-0001': ['BDD-210-01', 'EST-220-01'],
  'E-2027-0002': ['BDD-210-01', 'PRG-201-02', 'EST-220-01', 'RED-230-01', 'ING-110-03'],
  'E-2026-0145': ['BDD-210-01', 'EST-220-01', 'ING-110-03'],
  'E-2025-0310': ['BDD-210-01', 'PRG-201-02', 'EST-220-01', 'RED-230-01'],
  'E-2026-0201': ['BDD-210-01', 'RED-230-01'],
  'E-2026-0188': ['BDD-210-01', 'PRG-201-02', 'EST-220-01'],
}

export const listaNota: Nota[] = [
  { carne: 'E-2027-0001', idCurso: 'BDD-210-01', parcial1: 85, parcial2: 78, proyecto: 92 },
  { carne: 'E-2027-0002', idCurso: 'BDD-210-01', parcial1: 64, parcial2: 70, proyecto: 68 },
  { carne: 'E-2026-0145', idCurso: 'BDD-210-01', parcial1: 90, parcial2: 88, proyecto: 95 },
  { carne: 'E-2025-0310', idCurso: 'BDD-210-01', parcial1: 55, parcial2: 48, proyecto: 60 },
  { carne: 'E-2026-0201', idCurso: 'BDD-210-01', parcial1: 72, parcial2: 81, proyecto: null },
  { carne: 'E-2026-0188', idCurso: 'BDD-210-01', parcial1: 80, parcial2: 74, proyecto: 77 },
]

export const listaHistorial: RegistroHistorial[] = [
  { carne: 'E-2027-0001', periodo: 'III Cuatrimestre 2026', idCurso: 'MAT-101-02', notaFinal: 84 },
  { carne: 'E-2027-0001', periodo: 'III Cuatrimestre 2026', idCurso: 'PRG-101-01', notaFinal: 91 },
  { carne: 'E-2027-0001', periodo: 'III Cuatrimestre 2026', idCurso: 'ING-110-01', notaFinal: 88 },
]
