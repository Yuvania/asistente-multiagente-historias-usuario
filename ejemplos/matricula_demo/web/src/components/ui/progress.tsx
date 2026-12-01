import { cn } from '@/lib/utils'

export function Progress({ valor, className, tono = 'bg-primary' }: { valor: number; className?: string; tono?: string }) {
  return (
    <div className={cn('h-1.5 w-full rounded-full bg-zinc-100', className)} role="progressbar" aria-valuenow={valor} aria-valuemin={0} aria-valuemax={100}>
      <div className={cn('h-full rounded-full', tono)} style={{ width: `${Math.min(100, valor)}%` }} />
    </div>
  )
}
