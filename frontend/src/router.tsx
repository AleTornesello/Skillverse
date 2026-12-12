import { createBrowserRouter, Navigate } from 'react-router'

import { AppLayout } from './components/AppLayout'
import { CategoriesPage } from './pages/CategoriesPage'
import { CategoryItemsPage } from './pages/CategoryItemsPage'
import { RepositoryPage } from './pages/RepositoryPage'
import { HomePage } from './pages/HomePage'
import { StatsPage } from './pages/StatsPage'

export const routes = [
  {
    element: <AppLayout />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/stats', element: <StatsPage /> },
      { path: '/:kind', element: <CategoriesPage /> },
      { path: '/:kind/categories/:category', element: <CategoryItemsPage /> },
      { path: '/repositories/:owner/:name', element: <RepositoryPage /> },
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
]

export const router = createBrowserRouter(routes)
