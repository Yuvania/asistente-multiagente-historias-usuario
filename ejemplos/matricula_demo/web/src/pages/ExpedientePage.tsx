import { Link, useSearchParams } from 'react-router-dom'
import { PageHeader } from '@/components/layout/Layout'
import { Badge } from '@/components/ui/badge'
import { buttonVariants } from '@/components/ui/button'
import { Card, CardTitle, StatCard } from '@/components/ui/card'
import { Label, Select } from '@/components/ui/input'
import { Progress } from '@/components/ui/progress'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { listaEstudiante, matriculaActual } from '@/data/dato'
import { CREDITO_PLAN, PERIODO_ACTUAL } from '@/models/regla'
import { buscarCurso, creditoCurso, nombreMateria, nombreProfesor } from '@/services/catalogoService'
import { avanceCarrera, creditoAprobado, creditoMatriculado, historialPorPeriodo, promedioPonderado, proximaMateria } from '@/services/expedienteService'

export function ExpedientePage() {
  const [parametro, setParametro] = useSearchParams()
  const carne = parametro.get('carne') ?? 'E-2027-0001'
  const estudiante = listaEstudiante.find((e) => e.carne === carne)
  const listaActual = (matriculaActual[carne] ?? []).map(buscarCurso).filter((c) => c !== undefined)
  const promedio = promedioPonderado(carne)
  const avance = avanceCarrera(carne)

  return (
    <>
      <PageHeader titulo={estudiante?.nombre ?? 'Estudiante'} descripcion={`${carne} · ${estudiante?.carrera ?? ''} · ${estudiante?.correo ?? ''}`}>
        <div className="flex w-60 flex-col gap-1">
          <Label htmlFor="estudiante" className="sr-only">Estudiante</Label>
          <Select id="estudiante" value={carne} onChange={(e) => setParametro({ carne: e.target.value })}>
            {listaEstudiante.map((e) => <option key={e.carne} value={e.carne}>{e.nombre}</option>)}
          </Select>
        </div>
        <Link to="/matricula" className={buttonVariants({ variant: 'outline' })}>Matricular</Link>
      </PageHeader>

      <div className="grid grid-cols-[repeat(auto-fit,minmax(180px,1fr))] gap-4">
        <StatCard etiqueta="Promedio ponderado" valor={promedio === null ? '—' : String(promedio).replace('.', ',')} detalle="Por créditos, solo materias cerradas" />
        <StatCard etiqueta="Créditos aprobados" valor={creditoAprobado(carne)} detalle={`De ${CREDITO_PLAN} del plan de estudios`} />
        <StatCard etiqueta="Matriculados ahora" valor={creditoMatriculado(carne)} detalle={`${listaActual.length} cursos en ${PERIODO_ACTUAL}`} />
        <div className="flex flex-col gap-2 rounded-xl border border-borde bg-white p-5">
          <span className="text-[13px] font-medium text-texto-suave">Avance de la carrera</span>
          <span className="text-3xl font-bold tracking-tight">{avance}%</span>
          <Progress valor={avance} />
        </div>
      </div>

      <div className="flex flex-wrap items-start gap-4">
        <Card className="flex min-w-0 flex-[2_1_520px] flex-col gap-4">
          <CardTitle>Historial académico</CardTitle>
          <Periodo titulo={`${PERIODO_ACTUAL} · en curso`} listaFila={listaActual.map((curso) => ({ curso, nota: null, estado: 'En curso' }))} />
          {historialPorPeriodo(carne).map(({ periodo, listaRegistro }) => (
            <Periodo
              key={periodo}
              titulo={`${periodo} · cerrado`}
              listaFila={listaRegistro.map((r) => ({ curso: buscarCurso(r.idCurso)!, nota: r.notaFinal, estado: r.estado }))}
            />
          ))}
        </Card>

        <Card className="flex min-w-0 flex-[1_1_280px] flex-col gap-3">
          <CardTitle>Próximas materias del plan</CardTitle>
          {proximaMateria(carne).map((materia) => (
            <div key={materia.codigo} className="flex items-center justify-between gap-2 text-sm">
              <span>{materia.nombre} · {materia.codigo}</span>
              {materia.habilitada ? <Badge tono="exito">Habilitada</Badge> : <Badge tono="aviso">Requiere {materia.requisito}</Badge>}
            </div>
          ))}
          <p className="m-0 mt-1 text-xs text-texto-suave">Una materia queda habilitada cuando su requisito está aprobado.</p>
        </Card>
      </div>
    </>
  )
}

function Periodo({ titulo, listaFila }: { titulo: string; listaFila: { curso: NonNullable<ReturnType<typeof buscarCurso>>; nota: number | null; estado: string }[] }) {
  if (listaFila.length === 0) return null
  return (
    <div className="flex flex-col gap-2">
      <span className="text-[13px] font-semibold text-zinc-700">{titulo}</span>
      <Table minWidth={520}>
        <thead>
          <tr><Th>Materia</Th><Th>Profesor</Th><Th className="text-right">Créditos</Th><Th className="text-right">Nota</Th><Th>Estado</Th></tr>
        </thead>
        <tbody>
          {listaFila.map(({ curso, nota, estado }) => (
            <Tr key={curso.id}>
              <Td><div className="font-medium">{nombreMateria(curso.codigoMateria)}</div><div className="text-xs text-texto-suave">{curso.id}</div></Td>
              <Td>{nombreProfesor(curso.idProfesor)}</Td>
              <Td className="text-right">{creditoCurso(curso)}</Td>
              <Td className="text-right font-semibold">{nota ?? '—'}</Td>
              <Td><Badge tono={estado === 'Aprobado' ? 'exito' : estado === 'En curso' ? 'info' : estado === 'Ampliación' ? 'aviso' : 'error'}>{estado}</Badge></Td>
            </Tr>
          ))}
        </tbody>
      </Table>
    </div>
  )
}
