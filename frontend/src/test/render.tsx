import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import {
  createMemoryRouter,
  RouterProvider,
  type RouteObject,
} from 'react-router-dom'

import { AuthProvider } from '@/contexts/AuthContext'
import { ComparisonProvider } from '@/contexts/ComparisonContext'
import { ToastProvider } from '@/contexts/ToastContext'
import { appRoutes } from '@/routes'

function Providers({ children }: { children: ReactElement }) {
  return (
    <AuthProvider>
      <ToastProvider>
        <ComparisonProvider>{children}</ComparisonProvider>
      </ToastProvider>
    </AuthProvider>
  )
}

export function renderApp(initialEntries: string[] = ['/']) {
  const router = createMemoryRouter(appRoutes, { initialEntries })
  return render(
    <Providers>
      <RouterProvider router={router} />
    </Providers>,
  )
}

export function renderRoute(
  routes: RouteObject[],
  initialEntry: string,
) {
  const router = createMemoryRouter(routes, { initialEntries: [initialEntry] })
  return render(
    <Providers>
      <RouterProvider router={router} />
    </Providers>,
  )
}
