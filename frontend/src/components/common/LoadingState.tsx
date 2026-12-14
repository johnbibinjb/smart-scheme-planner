import { Loader2 } from 'lucide-react'

import { Skeleton } from '@/components/ui/skeleton'

interface LoadingStateProps {
  label?: string
  rows?: number
}

export function LoadingState({
  label = 'Loading',
  rows = 3,
}: LoadingStateProps) {
  return (
    <div role="status" aria-live="polite" aria-label={label} className="space-y-4">
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Loader2 className="size-4 animate-spin" aria-hidden="true" />
        <span>{label}…</span>
      </div>
      <div className="space-y-2">
        {Array.from({ length: rows }).map((_, index) => (
          <Skeleton
            key={index}
            className="h-14 w-full"
            aria-hidden="true"
          />
        ))}
      </div>
    </div>
  )
}
