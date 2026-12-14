import { createBrowserRouter, type RouteObject } from 'react-router-dom'

import { ProtectedRoute } from '@/components/auth/ProtectedRoute'
import { RequireCapability } from '@/components/auth/RequireCapability'
import { AppShell } from '@/layouts/AppShell'
import { AssessmentDetailPage } from '@/pages/AssessmentDetailPage'
import { ComparisonPage } from '@/pages/ComparisonPage'
import { CompliancePage } from '@/pages/CompliancePage'
import { ConvergencePage } from '@/pages/ConvergencePage'
import { DashboardPage } from '@/pages/DashboardPage'
import { LoginPage } from '@/pages/LoginPage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { PlanningRequirementsPage } from '@/pages/PlanningRequirementsPage'
import { ProjectDetailPage } from '@/pages/ProjectDetailPage'
import { ProjectFormPage } from '@/pages/ProjectFormPage'
import { ProjectsPage } from '@/pages/ProjectsPage'
import { RecommendationsPage } from '@/pages/RecommendationsPage'
import { ReportsPage } from '@/pages/ReportsPage'
import { RouteErrorPage } from '@/pages/RouteErrorPage'
import { SchemeDetailPage } from '@/pages/SchemeDetailPage'
import { SchemeDiscoveryPage } from '@/pages/SchemeDiscoveryPage'
import { SettingsPage } from '@/pages/SettingsPage'

export const appRoutes: RouteObject[] = [
  {
    path: '/login',
    element: <LoginPage />,
    errorElement: <RouteErrorPage />,
  },
  {
    path: '/',
    element: (
      <ProtectedRoute>
        <AppShell />
      </ProtectedRoute>
    ),
    errorElement: <RouteErrorPage />,
    children: [
      {
        index: true,
        element: <DashboardPage />,
      },
      {
        path: 'projects',
        element: (
          <RequireCapability capabilities={['projects:read']}>
            <ProjectsPage />
          </RequireCapability>
        ),
      },
      {
        path: 'projects/new',
        element: (
          <RequireCapability capabilities={['projects:write']}>
            <ProjectFormPage />
          </RequireCapability>
        ),
      },
      {
        path: 'projects/:projectId',
        element: (
          <RequireCapability capabilities={['projects:read']}>
            <ProjectDetailPage />
          </RequireCapability>
        ),
      },
      {
        path: 'projects/:projectId/edit',
        element: (
          <RequireCapability capabilities={['projects:write']}>
            <ProjectFormPage />
          </RequireCapability>
        ),
      },
      {
        path: 'planning',
        element: (
          <RequireCapability capabilities={['planning:run']}>
            <PlanningRequirementsPage />
          </RequireCapability>
        ),
      },
      {
        path: 'planning/recommendations',
        element: (
          <RequireCapability capabilities={['planning:run']}>
            <RecommendationsPage />
          </RequireCapability>
        ),
      },
      {
        path: 'schemes',
        element: (
          <RequireCapability capabilities={['catalogue:read']}>
            <SchemeDiscoveryPage />
          </RequireCapability>
        ),
      },
      {
        path: 'schemes/:schemeId',
        element: (
          <RequireCapability capabilities={['catalogue:read']}>
            <SchemeDetailPage />
          </RequireCapability>
        ),
      },
      {
        path: 'comparison',
        element: (
          <RequireCapability capabilities={['catalogue:read']}>
            <ComparisonPage />
          </RequireCapability>
        ),
      },
      {
        path: 'convergence',
        element: (
          <RequireCapability capabilities={['planning:run']}>
            <ConvergencePage />
          </RequireCapability>
        ),
      },
      {
        path: 'compliance',
        element: (
          <RequireCapability capabilities={['compliance:run', 'reports:read']}>
            <CompliancePage />
          </RequireCapability>
        ),
      },
      {
        path: 'compliance/:assessmentId',
        element: (
          <RequireCapability capabilities={['compliance:run', 'reports:read']}>
            <AssessmentDetailPage />
          </RequireCapability>
        ),
      },
      {
        path: 'reports',
        element: (
          <RequireCapability capabilities={['reports:read']}>
            <ReportsPage />
          </RequireCapability>
        ),
      },
      {
        path: 'settings',
        element: <SettingsPage />,
      },
      {
        path: '*',
        element: <NotFoundPage />,
      },
    ],
  },
]

export const router = createBrowserRouter(appRoutes)
