import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/button'

export function NotFoundPage() {
  return (
    <div className="mx-auto flex max-w-xl flex-col items-start py-16">
      <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-primary">
        404 · Not found
      </p>
      <h1 className="mt-3 font-display text-3xl font-semibold tracking-tight">
        This workspace route does not exist.
      </h1>
      <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
        Check the address or return to the dashboard. Planned functionality is
        only shown when it is implemented; this build does not expose placeholder
        pages as working controls.
      </p>
      <Button asChild className="mt-6">
        <Link to="/">
          <ArrowLeft aria-hidden="true" />
          Return to dashboard
        </Link>
      </Button>
    </div>
  )
}
