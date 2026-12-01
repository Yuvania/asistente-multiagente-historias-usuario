import type { HTMLAttributes } from 'react'
import { cn } from '@/lib/utils'

export function Card({ className, ...props }: HTMLAttributes<HTMLElement>) {
  return <section className={cn('rounded-xl border border-borde bg-white p-5', className)} {...props} />
}

export function CardTitle({ className, ...props }: HTMLAttributes<HTMLHeadingElement>) {
  return <h2 className={cn('m-0 text-base font-semibold', className)} {...props} />
}

/** Tarjeta de indicador: etiqueta, valor grande y detalle. */
export function StatCard({ etiqueta, valor, detalle, tono }: { etiqueta: string; valor: string | number; detalle?: string; tono?: string }) {
  return (
    <div className="flex flex-col gap-1 rounded-xl border border-borde bg-white p-5">
      <span className="text-[13px] font-medium text-texto-suave">{etiqueta}</span>
      <span className={cn('text-3xl font-bold tracking-tight', tono)}>{valor}</span>
      {detalle && <span className="text-xs text-texto-suave">{detalle}</span>}
    </div>
  )
}
