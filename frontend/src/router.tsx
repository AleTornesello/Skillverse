import { createBrowserRouter, Navigate } from 'react-router'

import { AppLayout } from './components/AppLayout'
import { RequireAuth } from './features/auth/RequireAuth'
import { AccountPage } from './pages/AccountPage'
import { AdminPage } from './pages/AdminPage'
import { IndexJobsPage } from './pages/IndexJobsPage'
import { PrivacyPage } from './pages/PrivacyPage'
import { ReportsPage } from './pages/ReportsPage'
import { TermsPage } from './pages/TermsPage'
import { CategoriesPage } from './pages/CategoriesPage'
import { CategoryItemsPage } from './pages/CategoryItemsPage'
import { RepositoryPage } from './pages/RepositoryPage'
import { HomePage } from './pages/HomePage'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'
import { ScanQueriesPage } from './pages/ScanQueriesPage'
import { StatsPage } from './pages/StatsPage'

export const routes = [
  {
    element: <AppLayout />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/stats', element: <StatsPage /> },
      { path: '/privacy', element: <PrivacyPage /> },
      { path: '/terms', element: <TermsPage /> },
      { path: '/login', element: <LoginPage /> },
      { path: '/register', element: <RegisterPage /> },
      {
        path: '/account',
        element: (
          <RequireAuth>
            <AccountPage />
          </RequireAuth>
        ),
      },
      {
        path: '/admin',
        element: (
          <RequireAuth>
            <AdminPage />
          </RequireAuth>
        ),
        children: [
          {
            path: 'index-jobs',
            element: (
              <RequireAuth permission="index-jobs:read">
                <IndexJobsPage />
              </RequireAuth>
            ),
          },
          {
            path: 'scan-queries',
            element: (
              <RequireAuth permission="scan-queries:manage">
                <ScanQueriesPage />
              </RequireAuth>
            ),
          },
          {
            path: 'reports',
            element: (
              <RequireAuth permission="reports:manage">
                <ReportsPage />
              </RequireAuth>
            ),
          },
        ],
      },
      { path: '/:kind', element: <CategoriesPage /> },
      { path: '/:kind/categories/:category', element: <CategoryItemsPage /> },
      { path: '/repositories/:owner/:name', element: <RepositoryPage /> },
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
]

export const router = createBrowserRouter(routes)
