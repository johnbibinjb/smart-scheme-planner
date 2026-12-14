import { AlertTriangle } from 'lucide-react'
import { isRouteErrorResponse, Link, useRouteError } from 'react-router-dom'

import { Button } from '@/components/ui/button'

export function RouteErrorPage() {
  const error = useRouteError()
  const message = isRouteErrorResponse(error)
    ? `${error.status} ${error.statusText}`
    : 'The page could not be rendered.'

  return (
    <div className="mx-auto flex max-w-xl flex-col items-start py-16">
      <span className="flex size-10 items-center justify-center rounded-lg bg-warning/10 text-warning">
        <AlertTriangle className="size-5" aria-hidden="true" />
      </span>
      <h1 className="mt-4 font-display text-3xl font-semibold tracking-tight">
        Something went wrong.
      </h1>
      <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
        {message} No diagnostic details are shown here. If this persists, record
        the time and the action you were taking so the issue can be traced.
      </p>
      <Button asChild className="mt-6">
        <Link to="/">Return to dashboard</Link>
      </Button>
    </div>
  )
}
