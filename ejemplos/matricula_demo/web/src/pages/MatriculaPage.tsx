import { useMemo, useState } from 'react'
import { Check, X } from 'lucide-react'
import { PageHeader } from '@/components/layout/Layout'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardTitle } from '@/components/ui/card'
import { Label, Select } from '@/components/ui/input'
import { Progress } from '@/components/ui/progress'
import { listaCurso, listaEstudiante, matriculaActual } from '@/data/dato'
import { FECHA_CIERRE_MATRICULA, MAXIMO_CREDITO_PERIODO, PERIODO_ACTUAL } from '@/models/regla'
import { creditoCurso, nombreMateria, nombreProfesor } from '@/services/catalogoService'
import { materiaAprobada, motivoBloqueo, totalCredito, validarMatricula } from '@/services/matriculaService'
import { cn } from '@/lib/utils'

export function MatriculaPage() {
  const [carne, setCarne] = useState('E-2027-0001')
  const [listaIdElegido, setListaIdElegido] = useState<string[]>(matriculaActual['E-2027-0001'] ?? [])
  const [confirmado, setConfirmado] = useState(false)

  const estudiante = listaEstudiante.find((e) => e.carne === carne)
  const listaElegido = useMemo(() => listaCurso.filter((curso) => listaIdElegido.includes(curso.id)), [listaIdElegido])
  const listaValidacion = validarMatricula(carne, listaElegido)
  const credito = totalCredito(listaElegido)
  const puedeConfirmar = listaElegido.length > 0 && listaValidacion.every((v) => v.cumple)

  const cambiarEstudiante = (nuevo: string) => {
    setCarne(nuevo)
    setListaIdElegido(matriculaActual[nuevo] ?? [])
    setConfirmado(false)
  }

  const alternar = (id: string) => {
    setListaIdElegido((actual) => (actual.includes(id) ? actual.filter((x) => x !== id) : [...actual, id]))
    setConfirmado(false)
  }

  return (
    <>
      <PageHeader titulo="Matrícula" descripcion={`${PERIODO_ACTUAL} · abierta hasta el ${FECHA_CIERRE_MATRICULA}`} />

      <Card className="flex flex-wrap items-center gap-4 py-4">
        <div className="flex h-11 w-11 items-center justify-center rounded-full bg-blue-50 font-semibold text-blue-700">
          {estudiante?.nombre.split(' ').slice(0, 2).map((parte) => parte[0]).join('')}
        </div>
        <div className="flex min-w-55 flex-1 flex-col gap-0.5">
          <span className="text-base font-semibold">{estudiante?.nombre}</span>
          <span className="text-[13px] text-texto-suave">{estudiante?.carne} · {estudiante?.carrera} · Estado: {estudiante?.estado}</span>
        </div>
        <div className="flex flex-col gap-0.5 text-[13px]">
          <span className="text-texto-suave">Materias aprobadas</span>
          <span className="font-medium">{materiaAprobada(carne).join(', ') || 'Ninguna'}</span>
        </div>
        <div className="flex w-64 flex-col gap-1">
          <Label htmlFor="estudiante">Estudiante</Label>
          <Select id="estudiante" value={carne} onChange={(e) => cambiarEstudiante(e.target.value)}>
            {listaEstudiante.map((e) => <option key={e.carne} value={e.carne}>{e.nombre}</option>)}
          </Select>
        </div>
      </Card>

      <div className="flex flex-wrap items-start gap-4">
        <Card className="flex min-w-0 flex-[2_1_520px] flex-col gap-2">
          <CardTitle className="mb-1">Cursos disponibles</CardTitle>
          {listaCurso.map((curso) => {
            const motivo = motivoBloqueo(curso, carne)
            const elegido = listaIdElegido.includes(curso.id)
            return (
              <label
                key={curso.id}
                className={cn(
                  'flex cursor-pointer items-center gap-3.5 rounded-[10px] border p-3',
                  elegido ? 'border-blue-300 bg-blue-50' : motivo ? 'border-borde bg-zinc-50' : 'border-borde bg-white',
                )}
              >
                <input type="checkbox" className="h-4.5 w-4.5 accent-primary" checked={elegido} disabled={Boolean(motivo) && !elegido} onChange={() => alternar(curso.id)} />
                <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                  <span className="text-sm font-medium">{nombreMateria(curso.codigoMateria)} <span className="font-normal text-texto-suave">· {curso.id}</span></span>
                  <span className="text-xs text-texto-suave">{curso.horario} · {nombreProfesor(curso.idProfesor)} · {creditoCurso(curso)} créditos · cupo {curso.matriculado}/{curso.cupo}</span>
                </div>
                {motivo === null ? <Badge tono="exito">Disponible</Badge> : motivo === 'Ya aprobada' ? <Badge>{motivo}</Badge> : motivo === 'Sin cupo' ? <Badge tono="error">{motivo}</Badge> : <Badge tono="aviso">{motivo}</Badge>}
              </label>
            )
          })}
        </Card>

        <Card className="flex min-w-0 flex-[1_1_300px] flex-col gap-3.5">
          <CardTitle>Resumen</CardTitle>
          <div className="flex flex-col gap-1.5">
            <div className="flex justify-between text-sm"><span className="text-texto-suave">Créditos</span><span className="font-semibold">{credito} / {MAXIMO_CREDITO_PERIODO}</span></div>
            <Progress valor={(credito / MAXIMO_CREDITO_PERIODO) * 100} tono={credito > MAXIMO_CREDITO_PERIODO ? 'bg-red-700' : 'bg-primary'} className="h-2" />
          </div>
          <div className="flex flex-col gap-1.5">
            {listaElegido.map((curso) => (
              <div key={curso.id} className="flex justify-between gap-2 text-sm"><span>{nombreMateria(curso.codigoMateria)}</span><span className="text-texto-suave">{creditoCurso(curso)} cr.</span></div>
            ))}
            {listaElegido.length === 0 && <span className="text-sm text-texto-suave">Seleccione al menos un curso.</span>}
          </div>
          <div className="flex flex-col gap-2 border-t border-zinc-100 pt-3">
            <span className="text-[13px] font-medium">Validaciones</span>
            {listaValidacion.map((validacion) => (
              <div key={validacion.texto} className="flex items-start gap-2 text-[13px]">
                {validacion.cumple
                  ? <Check size={16} className="mt-px shrink-0 text-green-700" aria-label="Cumple" />
                  : <X size={16} className="mt-px shrink-0 text-red-700" aria-label="No cumple" />}
                <span className={validacion.cumple ? 'text-zinc-700' : 'text-red-700'}>{validacion.texto}</span>
              </div>
            ))}
          </div>
          <Button size="lg" disabled={!puedeConfirmar} onClick={() => setConfirmado(true)}>Confirmar matrícula</Button>
          {confirmado && <div role="status" className="rounded-lg bg-green-100 p-3 text-[13px] text-green-800">Matrícula registrada. Se envió el comprobante a {estudiante?.correo}.</div>}
        </Card>
      </div>
    </>
  )
}
