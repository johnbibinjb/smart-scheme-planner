import { Landmark } from 'lucide-react'

import { cn } from '@/lib/utils'

interface LogoProps {
  compact?: boolean
  tone?: 'dark' | 'light'
  className?: string
}

export function Logo({ compact = false, tone = 'dark', className }: LogoProps) {
  const isDark = tone === 'dark'

  return (
    <div className={cn('flex items-center gap-3', className)}>
      <span
        aria-hidden="true"
        className={cn(
          'flex size-10 shrink-0 items-center justify-center rounded-lg text-white shadow-sm ring-1 ring-white/10',
          isDark ? 'bg-sidebar-accent' : 'bg-primary',
        )}
      >
        <Landmark className="size-5" strokeWidth={1.8} />
      </span>
      <span className="min-w-0">
        <span
          className={cn(
            'block truncate font-display text-lg font-semibold leading-tight',
            isDark ? 'text-sidebar-foreground' : 'text-foreground',
          )}
        >
          SchemeWise AI
        </span>
        {!compact ? (
          <span
            className={cn(
              'block truncate text-[11px] font-medium uppercase tracking-[0.16em]',
              isDark ? 'text-sidebar-muted' : 'text-muted-foreground',
            )}
          >
            DRDA Kanniyakumari
          </span>
        ) : null}
      </span>
    </div>
  )
}
