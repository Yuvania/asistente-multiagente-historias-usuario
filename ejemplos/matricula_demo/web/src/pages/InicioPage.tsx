import { Link } from 'react-router-dom'
import { TriangleAlert } from 'lucide-react'
import { PageHeader } from '@/components/layout/Layout'
import { Badge } from '@/components/ui/badge'
import { buttonVariants } from '@/components/ui/button'
import { Card, CardTitle, StatCard } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { listaCurso, listaEstudiante, listaMateria, listaNota, matriculaActual } from '@/data/dato'
import { FECHA_CIERRE_MATRICULA, PERIODO_ACTUAL } from '@/models/regla'
import { nombreMateria, nombreProfesor, porcentajeCupo } from '@/services/catalogoService'
import { calcularNotaFinal } from '@/services/notaService'

export function InicioPage() {
  const activo = listaEstudiante.filter((estudiante) => estudiante.estado === 'Activo').length
  const totalMatricula = Object.values(matriculaActual).reduce((suma, lista) => suma + lista.length, 0)
  const listaFinal = listaNota.map(calcularNotaFinal).filter((nota): nota is number => nota !== null)
  const promedio = listaFinal.length ? (listaFinal.reduce((a, b) => a + b, 0) / listaFinal.length).toFixed(1).replace('.', ',') : '—'
  const listaDemanda = [...listaCurso].sort((a, b) => porcentajeCupo(b) - porcentajeCupo(a)).slice(0, 4)
  const cursoLleno = listaCurso.filter((curso) => curso.matriculado >= curso.cupo).length
  const notaPendiente = listaNota.filter((nota) => calcularNotaFinal(nota) === null).length

  return (
    <>
      <PageHeader titulo="Inicio" descripcion={`Resumen del período ${PERIODO_ACTUAL}`}>
        <Link to="/matricula" className={buttonVariants()}>Nueva matrícula</Link>
      </PageHeader>

      <div className="grid grid-cols-[repeat(auto-fit,minmax(200px,1fr))] gap-4">
        <StatCard etiqueta="Estudiantes activos" valor={activo} detalle={`De ${listaEstudiante.length} registrados`} />
        <StatCard etiqueta="Cursos abiertos" valor={listaCurso.length} detalle={`De ${listaMateria.length} materias`} />
        <StatCard etiqueta="Matrículas del período" valor={totalMatricula} detalle={`Cierre: ${FECHA_CIERRE_MATRICULA}`} />
        <StatCard etiqueta="Promedio de notas" valor={promedio} detalle="Cursos con notas completas" />
      </div>

      <div className="flex flex-wrap items-start gap-4">
        <Card className="flex min-w-0 flex-[2_1_480px] flex-col gap-3">
          <div className="flex items-center justify-between gap-3">
            <CardTitle>Cursos con más demanda</CardTitle>
            <Link to="/cursos" className="text-[13px] font-medium text-blue-700 no-underline hover:text-blue-800">Ver todos</Link>
          </div>
          <Table minWidth={520}>
            <thead>
              <tr><Th>Curso</Th><Th>Profesor</Th><Th className="w-40">Cupo</Th><Th>Estado</Th></tr>
            </thead>
            <tbody>
              {listaDemanda.map((curso) => {
                const porcentaje = porcentajeCupo(curso)
                const lleno = curso.matriculado >= curso.cupo
                return (
                  <Tr key={curso.id}>
                    <Td><div className="font-medium">{nombreMateria(curso.codigoMateria)}</div><div className="text-xs text-texto-suave">{curso.codigoMateria} · Grupo {curso.grupo}</div></Td>
                    <Td>{nombreProfesor(curso.idProfesor)}</Td>
                    <Td><div className="flex items-center gap-2"><Progress valor={porcentaje} tono={lleno ? 'bg-red-700' : 'bg-primary'} /><span className="text-xs text-texto-suave">{curso.matriculado}/{curso.cupo}</span></div></Td>
                    <Td>{lleno ? <Badge tono="error">Lleno</Badge> : porcentaje >= 90 ? <Badge tono="aviso">Casi lleno</Badge> : <Badge tono="exito">Disponible</Badge>}</Td>
                  </Tr>
                )
              })}
            </tbody>
          </Table>
        </Card>

        <div className="flex min-w-0 flex-[1_1_280px] flex-col gap-4">
          <Card className="flex flex-col gap-3">
            <CardTitle>Fechas del período</CardTitle>
            {[
              ['Apertura de matrícula', '03/02/2027'],
              ['Cierre de matrícula', FECHA_CIERRE_MATRICULA],
              ['Inicio de lecciones', '01/03/2027'],
              ['Entrega de notas finales', '18/06/2027'],
            ].map(([texto, fecha]) => (
              <div key={texto} className="flex justify-between gap-3 text-sm"><span className="text-texto-suave">{texto}</span><span className="font-medium">{fecha}</span></div>
            ))}
          </Card>
          <Card className="flex flex-col gap-3">
            <CardTitle>Pendientes</CardTitle>
            <div className="flex items-start gap-2.5 text-sm"><TriangleAlert size={18} className="mt-px shrink-0 text-amber-700" aria-hidden="true" />{cursoLleno} cursos llenos con estudiantes en espera</div>
            <div className="flex items-start gap-2.5 text-sm"><TriangleAlert size={18} className="mt-px shrink-0 text-amber-700" aria-hidden="true" />{notaPendiente} estudiantes con notas incompletas</div>
            <Link to="/notas" className="text-[13px] font-medium text-blue-700 no-underline hover:text-blue-800">Ir a Notas</Link>
          </Card>
        </div>
      </div>
    </>
  )
}
