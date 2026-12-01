import { cn } from '@/lib/utils'

export interface OpcionTab {
  id: string
  etiqueta: string
}

/** Pestañas simples al estilo shadcn/ui. */
export function Tabs({ listaOpcion, activo, onCambiar, etiqueta }: { listaOpcion: OpcionTab[]; activo: string; onCambiar: (id: string) => void; etiqueta: string }) {
  return (
    <div role="tablist" aria-label={etiqueta} className="inline-flex gap-1 self-start rounded-[10px] bg-zinc-100 p-1">
      {listaOpcion.map((opcion) => (
        <button
          key={opcion.id}
          type="button"
          role="tab"
          aria-selected={opcion.id === activo}
          onClick={() => onCambiar(opcion.id)}
          className={cn(
            'h-[34px] rounded-[7px] px-3.5 text-sm font-medium',
            opcion.id === activo ? 'bg-white text-texto shadow-sm' : 'text-texto-suave hover:text-texto',
          )}
        >
          {opcion.etiqueta}
        </button>
      ))}
    </div>
  )
}
