import { useMemo, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { PageHeader } from '@/components/layout/Layout'
import { Badge, type BadgeProps } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardTitle } from '@/components/ui/card'
import { Input, Label, Select } from '@/components/ui/input'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { listaEstudiante as listaInicial, matriculaActual } from '@/data/dato'
import type { Estudiante, EstadoEstudiante } from '@/models/modelo'
import { EDAD_MINIMA } from '@/models/regla'
import { formatearTelefono, validarEstudiante, type DatoEstudiante } from '@/services/estudianteService'
import { creditoMatriculado } from '@/services/expedienteService'

const tonoEstado: Record<EstadoEstudiante, BadgeProps['tono']> = { Activo: 'exito', Suspendido: 'error', Inactivo: 'neutro' }
const listaCarrera = ['Ingeniería de Software', 'Ciencia de Datos', 'Ciberseguridad']
const datoVacio: DatoEstudiante = { nombre: '', correo: '', telefono: '', fechaNacimiento: '', carrera: '' }

export function EstudiantePage() {
  const [listaEstudiante, setListaEstudiante] = useState<Estudiante[]>(listaInicial)
  const [busqueda, setBusqueda] = useState('')
  const [dato, setDato] = useState<DatoEstudiante>(datoVacio)
  const [error, setError] = useState<ReturnType<typeof validarEstudiante>>({})
  const [mensaje, setMensaje] = useState('')

  const listaFiltrada = useMemo(() => {
    const texto = busqueda.toLowerCase().trim()
    return listaEstudiante.filter((e) => !texto || e.carne.toLowerCase().includes(texto) || e.nombre.toLowerCase().includes(texto))
  }, [busqueda, listaEstudiante])

  const cambiar = (campo: keyof DatoEstudiante) => (valor: string) => setDato((actual) => ({ ...actual, [campo]: valor }))

  const guardar = (evento: FormEvent) => {
    evento.preventDefault()
    const resultado = validarEstudiante(dato)
    setError(resultado)
    if (Object.keys(resultado).length > 0) {
      setMensaje('')
      return
    }
    const consecutivo = String(listaEstudiante.length + 1).padStart(4, '0')
    const nuevo: Estudiante = { ...dato, carne: `E-2027-${consecutivo}`, telefono: dato.telefono.replace(/\D/g, ''), estado: 'Activo' }
    setListaEstudiante((actual) => [nuevo, ...actual])
    setDato(datoVacio)
    setMensaje(`Estudiante ${nuevo.carne} registrado.`)
  }

  return (
    <>
      <PageHeader titulo="Estudiantes" descripcion="Registro de estudiantes y su estado académico" />

      <div className="flex flex-wrap items-start gap-4">
        <Card className="flex min-w-0 flex-[2_1_520px] flex-col gap-4">
          <Label htmlFor="buscar" className="sr-only">Buscar estudiante</Label>
          <Input id="buscar" type="search" placeholder="Buscar por carné o nombre" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} />
          <Table minWidth={680}>
            <thead>
              <tr><Th>Carné</Th><Th>Nombre</Th><Th>Teléfono</Th><Th>Carrera</Th><Th className="text-right">Créditos</Th><Th>Estado</Th><Th><span className="sr-only">Acciones</span></Th></tr>
            </thead>
            <tbody>
              {listaFiltrada.map((e) => (
                <Tr key={e.carne}>
                  <Td className="tabular-nums text-zinc-700">{e.carne}</Td>
                  <Td><div className="font-medium">{e.nombre}</div><div className="text-xs text-texto-suave">{e.correo}</div></Td>
                  <Td className="tabular-nums">{formatearTelefono(e.telefono)}</Td>
                  <Td>{e.carrera}</Td>
                  <Td className="text-right tabular-nums">{matriculaActual[e.carne] ? creditoMatriculado(e.carne) : 0}</Td>
                  <Td><Badge tono={tonoEstado[e.estado]}>{e.estado}</Badge></Td>
                  <Td className="text-right"><Link to={`/expediente?carne=${e.carne}`} className="text-[13px] font-medium text-blue-700 no-underline hover:text-blue-800">Ver expediente</Link></Td>
                </Tr>
              ))}
            </tbody>
          </Table>
          {listaFiltrada.length === 0 && <p className="m-0 p-6 text-center text-sm text-texto-suave">No hay estudiantes que coincidan con la búsqueda.</p>}
          <span className="text-[13px] text-texto-suave">Mostrando {listaFiltrada.length} de {listaEstudiante.length} estudiantes</span>
        </Card>

        <Card className="flex min-w-0 flex-[1_1_300px] flex-col gap-3.5" aria-labelledby="titulo-form">
          <div className="flex flex-col gap-1">
            <CardTitle id="titulo-form">Nuevo estudiante</CardTitle>
            <p className="m-0 text-[13px] text-texto-suave">Los campos con * son obligatorios.</p>
          </div>
          <form className="flex flex-col gap-3.5" onSubmit={guardar} noValidate>
            <Campo id="f-nombre" etiqueta="Nombre completo *" error={error.nombre}>
              <Input id="f-nombre" value={dato.nombre} onChange={(e) => cambiar('nombre')(e.target.value)} aria-invalid={Boolean(error.nombre)} />
            </Campo>
            <Campo id="f-correo" etiqueta="Correo electrónico *" error={error.correo}>
              <Input id="f-correo" type="email" value={dato.correo} onChange={(e) => cambiar('correo')(e.target.value)} aria-invalid={Boolean(error.correo)} />
            </Campo>
            <div className="flex flex-wrap gap-3">
              <Campo id="f-tel" etiqueta="Teléfono *" error={error.telefono} className="flex-[1_1_120px]">
                <Input id="f-tel" inputMode="numeric" placeholder="8812-3456" value={dato.telefono} onChange={(e) => cambiar('telefono')(e.target.value)} aria-invalid={Boolean(error.telefono)} />
              </Campo>
              <Campo id="f-fecha" etiqueta="Fecha de nacimiento *" error={error.fechaNacimiento} ayuda={`dd/mm/aaaa · mínimo ${EDAD_MINIMA} años`} className="flex-[1_1_120px]">
                <Input id="f-fecha" placeholder="dd/mm/aaaa" value={dato.fechaNacimiento} onChange={(e) => cambiar('fechaNacimiento')(e.target.value)} aria-invalid={Boolean(error.fechaNacimiento)} />
              </Campo>
            </div>
            <Campo id="f-carrera" etiqueta="Carrera *" error={error.carrera}>
              <Select id="f-carrera" value={dato.carrera} onChange={(e) => cambiar('carrera')(e.target.value)} aria-invalid={Boolean(error.carrera)}>
                <option value="">Seleccione...</option>
                {listaCarrera.map((carrera) => <option key={carrera}>{carrera}</option>)}
              </Select>
            </Campo>
            <div className="flex justify-center gap-2 pt-1.5">
              <Button variant="outline" onClick={() => { setDato(datoVacio); setError({}); setMensaje('') }}>Cancelar</Button>
              <Button type="submit">Guardar</Button>
            </div>
            {mensaje && <div role="status" className="rounded-lg bg-green-100 p-3 text-[13px] text-green-800">{mensaje}</div>}
          </form>
        </Card>
      </div>
    </>
  )
}

function Campo({ id, etiqueta, error, ayuda, className, children }: { id: string; etiqueta: string; error?: string; ayuda?: string; className?: string; children: React.ReactNode }) {
  return (
    <div className={`flex flex-col gap-1.5 ${className ?? ''}`}>
      <Label htmlFor={id}>{etiqueta}</Label>
      {children}
      {error ? <span className="text-xs text-red-700">{error}</span> : ayuda && <span className="text-xs text-texto-suave">{ayuda}</span>}
    </div>
  )
}
