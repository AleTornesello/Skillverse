import { createBrowserRouter, Navigate } from 'react-router'

import { WelcomePage } from './pages/WelcomePage'

export const router = createBrowserRouter([
  { path: '/', element: <WelcomePage /> },
  { path: '*', element: <Navigate to="/" replace /> },
])
