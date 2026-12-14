import { ArrowLeft, ShieldX } from 'lucide-react'
import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'

interface AccessDeniedProps {
  title?: string
  description?: string
}

export function AccessDenied({
  title = 'Your role cannot open this workspace',
  description = 'The backend permissions for your account do not include this action. If you believe this is wrong, ask an administrator to review your role grant and geographic scope.',
}: AccessDeniedProps) {
  return (
    <div className="mx-auto max-w-2xl py-10">
      <Card>
        <CardContent className="flex flex-col items-start p-8">
          <span className="flex size-11 items-center justify-center rounded-full bg-warning/10 text-warning">
            <ShieldX className="size-5" aria-hidden="true" />
          </span>
          <h1 className="mt-4 font-display text-2xl font-semibold tracking-tight">
            {title}
          </h1>
          <p className="mt-3 max-w-xl text-sm leading-relaxed text-muted-foreground">
            {description}
          </p>
          <p className="mt-4 rounded-md border bg-muted/40 px-3 py-2 text-xs text-muted-foreground">
            Backend authorization is authoritative. Hiding a control in the
            interface is never treated as a security boundary.
          </p>
          <Button asChild className="mt-6">
            <Link to="/">
              <ArrowLeft aria-hidden="true" />
              Back to dashboard
            </Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  )
}
