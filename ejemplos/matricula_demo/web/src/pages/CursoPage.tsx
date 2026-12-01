import { useState } from 'react'
import { PageHeader } from '@/components/layout/Layout'
import { Card } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { Tabs } from '@/components/ui/tabs'
import { listaCurso, listaMateria, listaProfesor } from '@/data/dato'
import { creditoCurso, cursoAbiertoPorMateria, cursoPorProfesor, nombreMateria, nombreProfesor, porcentajeCupo } from '@/services/catalogoService'

const listaTab = [
  { id: 'cursos', etiqueta: 'Cursos del período' },
  { id: 'materias', etiqueta: 'Materias' },
  { id: 'profesores', etiqueta: 'Profesores' },
]

export function CursoPage() {
  const [tab, setTab] = useState('cursos')

  return (
    <>
      <PageHeader titulo="Cursos y materias" descripcion="Una materia se ofrece en uno o más cursos (grupos) por período" />
      <Tabs etiqueta="Catálogos" listaOpcion={listaTab} activo={tab} onCambiar={setTab} />

      <Card>
        {tab === 'cursos' && (
          <Table minWidth={860}>
            <thead>
              <tr><Th>Curso</Th><Th className="text-right">Créditos</Th><Th>Profesor</Th><Th>Horario</Th><Th>Aula</Th><Th>Requisito</Th><Th className="w-36">Cupo</Th></tr>
            </thead>
            <tbody>
              {listaCurso.map((curso) => {
                const lleno = curso.matriculado >= curso.cupo
                const requisito = listaMateria.find((m) => m.codigo === curso.codigoMateria)?.requisito
                return (
                  <Tr key={curso.id}>
                    <Td><div className="font-medium">{nombreMateria(curso.codigoMateria)}</div><div className="text-xs text-texto-suave">{curso.codigoMateria} · Grupo {curso.grupo}</div></Td>
                    <Td className="text-right">{creditoCurso(curso)}</Td>
                    <Td>{nombreProfesor(curso.idProfesor)}</Td>
                    <Td className="whitespace-nowrap">{curso.horario}</Td>
                    <Td>{curso.aula}</Td>
                    <Td className="text-zinc-700">{requisito ?? 'Ninguno'}</Td>
                    <Td><div className="flex items-center gap-2"><Progress valor={porcentajeCupo(curso)} tono={lleno ? 'bg-red-700' : 'bg-primary'} /><span className="text-xs text-texto-suave">{curso.matriculado}/{curso.cupo}</span></div></Td>
                  </Tr>
                )
              })}
            </tbody>
          </Table>
        )}
        {tab === 'materias' && (
          <Table minWidth={620}>
            <thead>
              <tr><Th>Código</Th><Th>Materia</Th><Th className="text-right">Créditos</Th><Th>Requisito</Th><Th className="text-right">Cursos abiertos</Th></tr>
            </thead>
            <tbody>
              {listaMateria.map((materia) => (
                <Tr key={materia.codigo}>
                  <Td className="text-zinc-700">{materia.codigo}</Td>
                  <Td className="font-medium">{materia.nombre}</Td>
                  <Td className="text-right">{materia.creditos}</Td>
                  <Td className="text-zinc-700">{materia.requisito ?? 'Ninguno'}</Td>
                  <Td className="text-right">{cursoAbiertoPorMateria(materia.codigo).length}</Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
        {tab === 'profesores' && (
          <Table minWidth={620}>
            <thead>
              <tr><Th>Profesor</Th><Th>Especialidad</Th><Th>Cursos asignados</Th></tr>
            </thead>
            <tbody>
              {listaProfesor.map((profesor) => (
                <Tr key={profesor.id}>
                  <Td><div className="font-medium">{profesor.nombre}</div><div className="text-xs text-texto-suave">{profesor.correo}</div></Td>
                  <Td>{profesor.especialidad}</Td>
                  <Td className="text-zinc-700">{cursoPorProfesor(profesor.id).map((curso) => curso.id).join(', ') || 'Sin cursos'}</Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
      <p className="m-0 text-[13px] text-texto-suave">Reglas: un curso no puede superar su cupo; para matricular un curso hay que haber aprobado su requisito; un estudiante no puede tener dos cursos a la misma hora.</p>
    </>
  )
}
