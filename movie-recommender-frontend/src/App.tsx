import { RouterProvider } from 'react-router-dom'
import { AuthProvider } from './context/AuthProvider'
import { LibraryProvider } from './context/LibraryProvider'
import { ToastProvider } from './context/ToastProvider'
import { router } from './router'

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <LibraryProvider>
          <RouterProvider router={router} />
        </LibraryProvider>
      </AuthProvider>
    </ToastProvider>
  )
}
