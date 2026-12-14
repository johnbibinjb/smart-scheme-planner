import { RouterProvider } from 'react-router-dom'

import { AuthProvider } from '@/contexts/AuthContext'
import { ComparisonProvider } from '@/contexts/ComparisonContext'
import { ToastProvider } from '@/contexts/ToastContext'
import { router } from '@/routes'

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <ComparisonProvider>
          <RouterProvider router={router} />
        </ComparisonProvider>
      </ToastProvider>
    </AuthProvider>
  )
}
