import type { InputHTMLAttributes, LabelHTMLAttributes, SelectHTMLAttributes } from 'react'
import { cn } from '@/lib/utils'

const baseCampo =
  'h-10 w-full rounded-lg border border-borde bg-white px-3 text-sm text-texto outline-none focus-visible:border-primary focus-visible:ring-2 focus-visible:ring-blue-200 aria-[invalid=true]:border-red-700'

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(baseCampo, className)} {...props} />
}

export function Select({ className, ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={cn(baseCampo, 'px-2.5', className)} {...props} />
}

export function Label({ className, ...props }: LabelHTMLAttributes<HTMLLabelElement>) {
  return <label className={cn('text-[13px] font-medium', className)} {...props} />
}
