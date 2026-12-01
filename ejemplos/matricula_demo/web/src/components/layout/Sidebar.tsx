import { NavLink } from 'react-router-dom'
import { BookOpen, ClipboardCheck, FileText, GraduationCap, House, Users } from 'lucide-react'
import { cn } from '@/lib/utils'

const listaOpcion = [
  { ruta: '/', etiqueta: 'Inicio', Icono: House },
  { ruta: '/estudiantes', etiqueta: 'Estudiantes', Icono: Users },
  { ruta: '/cursos', etiqueta: 'Cursos y materias', Icono: BookOpen },
  { ruta: '/matricula', etiqueta: 'Matrícula', Icono: ClipboardCheck },
  { ruta: '/notas', etiqueta: 'Notas', Icono: FileText },
  { ruta: '/expediente', etiqueta: 'Expediente', Icono: GraduationCap },
]

export function Sidebar() {
  return (
    <nav aria-label="Menú principal" className="flex flex-col gap-6 border-b border-borde bg-white p-4 md:min-h-screen md:w-62 md:shrink-0 md:border-r md:border-b-0 md:px-4 md:py-5">
      <div className="flex items-center gap-2.5 px-2">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-white">
          <GraduationCap size={18} aria-hidden="true" />
        </div>
        <div className="flex flex-col">
          <span className="text-[15px] font-semibold">Matrícula Demo</span>
          <span className="text-xs text-texto-suave">Instituto Demo</span>
        </div>
      </div>
      <div className="flex flex-row flex-wrap gap-1 md:flex-col">
        <span className="hidden px-3 pb-1.5 text-xs font-medium text-texto-suave md:block">Gestión académica</span>
        {listaOpcion.map(({ ruta, etiqueta, Icono }) => (
          <NavLink
            key={ruta}
            to={ruta}
            end={ruta === '/'}
            className={({ isActive }) =>
              cn(
                'flex min-h-10 items-center gap-2.5 rounded-lg px-3 text-sm font-medium no-underline',
                isActive ? 'bg-blue-50 font-semibold text-blue-700' : 'text-zinc-700 hover:bg-zinc-100',
              )
            }
          >
            <Icono size={18} aria-hidden="true" />
            {etiqueta}
          </NavLink>
        ))}
      </div>
      <div className="mt-auto hidden items-center gap-2.5 rounded-[10px] border border-borde p-3 md:flex">
        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-zinc-100 text-[13px] font-semibold">AD</div>
        <div className="flex min-w-0 flex-col">
          <span className="text-[13px] font-medium">Administración</span>
          <span className="text-xs text-texto-suave">Rol: Registro académico</span>
        </div>
      </div>
    </nav>
  )
}
