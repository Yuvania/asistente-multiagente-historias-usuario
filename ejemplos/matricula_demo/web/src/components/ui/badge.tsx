import { cva, type VariantProps } from 'class-variance-authority'
import type { HTMLAttributes } from 'react'
import { cn } from '@/lib/utils'

const badgeVariants = cva('inline-flex items-center whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium', {
  variants: {
    tono: {
      exito: 'bg-green-100 text-green-800',
      aviso: 'bg-amber-100 text-amber-800',
      error: 'bg-red-100 text-red-800',
      info: 'bg-blue-50 text-blue-700',
      neutro: 'bg-zinc-100 text-zinc-700',
    },
  },
  defaultVariants: { tono: 'neutro' },
})

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export function Badge({ className, tono, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ tono }), className)} {...props} />
}
