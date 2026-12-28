import type { ComponentType } from 'react'
import { createBrowserRouter } from 'react-router-dom'
import { AppLayout } from './components/layout/AppLayout'
import { ProtectedRoute } from './components/layout/ProtectedRoute'
import { PageLoader } from './components/ui/Spinner'
import { HomePage } from './pages/HomePage'
import { NotFoundPage } from './pages/NotFoundPage'
import { RouteErrorPage } from './pages/RouteErrorPage'

/** Loads a page's code when it is first visited. */
const page = (load: () => Promise<ComponentType>) => async () => ({ Component: await load() })

export const router = createBrowserRouter([
  {
    Component: AppLayout,
    ErrorBoundary: RouteErrorPage,
    HydrateFallback: PageLoader,
    children: [
      {
        ErrorBoundary: RouteErrorPage,
        children: [
          { index: true, Component: HomePage },
          {
            path: 'discover',
            lazy: page(() => import('./pages/DiscoverPage').then((m) => m.DiscoverPage)),
          },
          {
            path: 'titles/:titleId',
            lazy: page(() => import('./pages/TitlePage').then((m) => m.TitlePage)),
          },
          {
            path: 'login',
            lazy: page(() => import('./pages/LoginPage').then((m) => m.LoginPage)),
          },
          {
            path: 'register',
            lazy: page(() => import('./pages/RegisterPage').then((m) => m.RegisterPage)),
          },
          {
            Component: ProtectedRoute,
            children: [
              {
                path: 'onboarding',
                lazy: page(() => import('./pages/OnboardingPage').then((m) => m.OnboardingPage)),
              },
              {
                path: 'watchlist',
                lazy: page(() => import('./pages/WatchlistPage').then((m) => m.WatchlistPage)),
              },
              {
                path: 'favorites',
                lazy: page(() => import('./pages/FavoritesPage').then((m) => m.FavoritesPage)),
              },
              {
                path: 'profile',
                lazy: page(() => import('./pages/ProfilePage').then((m) => m.ProfilePage)),
              },
            ],
          },
          { path: '*', Component: NotFoundPage },
        ],
      },
    ],
  },
])
