import { useState } from 'react'
import { PageHeader } from '@/components/layout/Layout'
import { Badge, type BadgeProps } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, StatCard } from '@/components/ui/card'
import { Label, Select } from '@/components/ui/input'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { listaCurso, listaEstudiante, listaNota as listaNotaInicial, matriculaActual } from '@/data/dato'
import type { EstadoNota, Nota } from '@/models/modelo'
import { NOTA_AMPLIACION, NOTA_APROBACION, PESO_NOTA } from '@/models/regla'
import { nombreMateria, nombreProfesor } from '@/services/catalogoService'
import { calcularNotaFinal, estadoNota } from '@/services/notaService'

const tonoEstado: Record<EstadoNota, BadgeProps['tono']> = { Aprobado: 'exito', 'Ampliación': 'aviso', Reprobado: 'error', Pendiente: 'neutro' }
type CampoNota = 'parcial1' | 'parcial2' | 'proyecto'
const porcentaje = (peso: number) => `${Math.round(peso * 100)}%`

export function NotaPage() {
  const [idCurso, setIdCurso] = useState('BDD-210-01')
  const [listaNota, setListaNota] = useState<Nota[]>(listaNotaInicial)
  const [publicado, setPublicado] = useState(false)

  const curso = listaCurso.find((c) => c.id === idCurso)
  const listaCarne = Object.entries(matriculaActual).filter(([, lista]) => lista.includes(idCurso)).map(([carne]) => carne)
  const listaFila = listaCarne.map((carne) => {
    const nota = listaNota.find((n) => n.carne === carne && n.idCurso === idCurso) ?? { carne, idCurso, parcial1: null, parcial2: null, proyecto: null }
    const final = calcularNotaFinal(nota)
    return { nota, final, estado: estadoNota(final), nombre: listaEstudiante.find((e) => e.carne === carne)?.nombre ?? carne }
  })
  const listaFinal = listaFila.map((fila) => fila.final).filter((n): n is number => n !== null)
  const faltan = listaFinal.length < listaFila.length || listaFila.length === 0
  const contar = (estado: EstadoNota) => listaFila.filter((fila) => fila.estado === estado).length

  const cambiar = (carne: string, campo: CampoNota, texto: string) => {
    const valor = texto.trim() === '' ? null : Number(texto)
    setPublicado(false)
    setListaNota((actual) => {
      const existe = actual.some((n) => n.carne === carne && n.idCurso === idCurso)
      if (!existe) return [...actual, { carne, idCurso, parcial1: null, parcial2: null, proyecto: null, [campo]: valor }]
      return actual.map((n) => (n.carne === carne && n.idCurso === idCurso ? { ...n, [campo]: valor } : n))
    })
  }

  return (
    <>
      <PageHeader titulo="Notas" descripcion={curso ? `${nombreMateria(curso.codigoMateria)} · ${curso.codigoMateria} Grupo ${curso.grupo} · Prof. ${nombreProfesor(curso.idProfesor)}` : ''}>
        <div className="flex w-56 flex-col gap-1">
          <Label htmlFor="curso" className="sr-only">Curso</Label>
          <Select id="curso" value={idCurso} onChange={(e) => { setIdCurso(e.target.value); setPublicado(false) }}>
            {listaCurso.map((c) => <option key={c.id} value={c.id}>{c.id} · {nombreMateria(c.codigoMateria)}</option>)}
          </Select>
        </div>
        <Button disabled={faltan} onClick={() => setPublicado(true)}>Publicar notas</Button>
      </PageHeader>

      <div className="grid grid-cols-[repeat(auto-fit,minmax(160px,1fr))] gap-4">
        <StatCard etiqueta="Aprobados" valor={contar('Aprobado')} tono="text-green-700" />
        <StatCard etiqueta="En ampliación" valor={contar('Ampliación')} tono="text-amber-700" />
        <StatCard etiqueta="Reprobados" valor={contar('Reprobado')} tono="text-red-700" />
        <StatCard etiqueta="Promedio del curso" valor={listaFinal.length ? (listaFinal.reduce((a, b) => a + b, 0) / listaFinal.length).toFixed(1).replace('.', ',') : '—'} />
      </div>

      <Card>
        <Table minWidth={760}>
          <thead>
            <tr>
              <Th>Estudiante</Th>
              <Th className="text-right">Parcial 1 ({porcentaje(PESO_NOTA.parcial1)})</Th>
              <Th className="text-right">Parcial 2 ({porcentaje(PESO_NOTA.parcial2)})</Th>
              <Th className="text-right">Proyecto ({porcentaje(PESO_NOTA.proyecto)})</Th>
              <Th className="text-right">Nota final</Th>
              <Th>Estado</Th>
            </tr>
          </thead>
          <tbody>
            {listaFila.map(({ nota, final, estado, nombre }) => (
              <Tr key={nota.carne}>
                <Td><div className="font-medium">{nombre}</div><div className="text-xs text-texto-suave">{nota.carne}</div></Td>
                {(['parcial1', 'parcial2', 'proyecto'] as CampoNota[]).map((campo) => (
                  <Td key={campo} className="text-right">
                    <input
                      inputMode="numeric"
                      aria-label={`${campo} de ${nombre}`}
                      value={nota[campo] ?? ''}
                      onChange={(e) => cambiar(nota.carne, campo, e.target.value)}
                      className="h-9 w-18 rounded-lg border border-borde bg-white px-2 text-right text-sm outline-none focus-visible:border-primary focus-visible:ring-2 focus-visible:ring-blue-200"
                    />
                  </Td>
                ))}
                <Td className="text-right font-semibold tabular-nums">{final ?? '—'}</Td>
                <Td><Badge tono={tonoEstado[estado]}>{estado}</Badge></Td>
              </Tr>
            ))}
          </tbody>
        </Table>
        {listaFila.length === 0 && <p className="m-0 p-6 text-center text-sm text-texto-suave">Este curso no tiene estudiantes matriculados.</p>}
      </Card>
      {publicado && <div role="status" className="rounded-lg bg-green-100 p-3 text-[13px] text-green-800">Notas publicadas. Los estudiantes ya pueden verlas en su expediente.</div>}
      <p className="m-0 text-[13px] text-texto-suave">
        Nota final = Parcial 1 × {porcentaje(PESO_NOTA.parcial1)} + Parcial 2 × {porcentaje(PESO_NOTA.parcial2)} + Proyecto × {porcentaje(PESO_NOTA.proyecto)}, redondeada a entero.
        {' '}{NOTA_APROBACION} o más: Aprobado · de {NOTA_AMPLIACION} a {NOTA_APROBACION - 1}: Ampliación · menos de {NOTA_AMPLIACION}: Reprobado. Las notas van de 0 a 100.
      </p>
    </>
  )
}
