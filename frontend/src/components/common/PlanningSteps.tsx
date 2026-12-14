import { Link, useLocation } from 'react-router-dom'

import { cn } from '@/lib/utils'

const steps = [
  { number: 1, label: 'Requirements', to: '/planning' },
  { number: 2, label: 'Discovery', to: '/schemes' },
  { number: 3, label: 'Recommendations', to: '/planning/recommendations' },
  { number: 4, label: 'Comparison', to: '/comparison' },
  { number: 5, label: 'Convergence', to: '/convergence' },
] as const

export function PlanningSteps({ current }: { current: 1 | 2 | 3 | 4 | 5 }) {
  const location = useLocation()
  const projectId = new URLSearchParams(location.search).get('project')
  const query = projectId ? `?project=${encodeURIComponent(projectId)}` : ''

  return (
    <nav
      aria-label="Scheme planning steps"
      className="overflow-x-auto rounded-xl border bg-card p-2"
    >
      <ol className="flex min-w-max items-stretch gap-1">
        {steps.map((step) => {
          const active = step.number === current
          const completed = step.number < current
          return (
            <li key={step.number} className="flex-1">
              <Link
                to={`${step.to}${query}`}
                aria-current={active ? 'step' : undefined}
                className={cn(
                  'flex items-center gap-2 rounded-lg px-3 py-2 text-sm transition-colors',
                  active
                    ? 'bg-primary text-primary-foreground'
                    : 'text-muted-foreground hover:bg-muted hover:text-foreground',
                )}
              >
                <span
                  className={cn(
                    'flex size-6 shrink-0 items-center justify-center rounded-full border text-[11px] font-semibold',
                    active
                      ? 'border-primary-foreground/40 bg-primary-foreground/15'
                      : completed
                        ? 'border-success/30 bg-success/10 text-success'
                        : 'border-border bg-background',
                  )}
                >
                  {step.number}
                </span>
                <span className="whitespace-nowrap font-medium">{step.label}</span>
              </Link>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
