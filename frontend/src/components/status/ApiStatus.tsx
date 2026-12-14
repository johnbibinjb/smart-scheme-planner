import { CheckCircle2, Loader2, RefreshCw, WifiOff } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { useApiHealth } from '@/hooks/useApiHealth'
import { cn } from '@/lib/utils'

interface ApiStatusProps {
  className?: string
}

export function ApiStatus({ className }: ApiStatusProps) {
  const health = useApiHealth()

  if (health.status === 'checking') {
    return (
      <div
        role="status"
        aria-live="polite"
        className={cn(
          'flex items-center gap-3 rounded-lg border bg-muted/60 px-4 py-3',
          className,
        )}
      >
        <Loader2
          className="size-4 shrink-0 animate-spin text-muted-foreground"
          aria-hidden="true"
        />
        <div>
          <p className="text-sm font-semibold">Checking API connection</p>
          <p className="text-xs text-muted-foreground">
            Waiting for the FastAPI health endpoint.
          </p>
        </div>
      </div>
    )
  }

  if (health.status === 'online') {
    return (
      <div
        role="status"
        aria-live="polite"
        className={cn(
          'flex items-center gap-3 rounded-lg border border-success/20 bg-success/5 px-4 py-3',
          className,
        )}
      >
        <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-success/10 text-success">
          <CheckCircle2 className="size-4" aria-hidden="true" />
        </span>
        <div className="min-w-0">
          <p className="text-sm font-semibold text-success">API connected</p>
          <p className="truncate text-xs text-muted-foreground">
            {health.data.service} v{health.data.version} ·{' '}
            {health.data.environment}
          </p>
        </div>
      </div>
    )
  }

  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col gap-3 rounded-lg border border-warning/25 bg-warning/5 px-4 py-3 sm:flex-row sm:items-center sm:justify-between',
        className,
      )}
    >
      <div className="flex items-start gap-3">
        <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-warning/10 text-warning">
          <WifiOff className="size-4" aria-hidden="true" />
        </span>
        <div>
          <p className="text-sm font-semibold text-warning">API unavailable</p>
          <p className="text-xs text-muted-foreground">{health.message}</p>
        </div>
      </div>
      <Button
        type="button"
        variant="outline"
        size="sm"
        onClick={health.retry}
        className="shrink-0"
      >
        <RefreshCw aria-hidden="true" />
        Retry
      </Button>
    </div>
  )
}
