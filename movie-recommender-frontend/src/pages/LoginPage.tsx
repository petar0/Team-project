import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { AuthPanel } from '../components/forms/AuthPanel'
import { TextField } from '../components/forms/TextField'
import { Button } from '../components/ui/Button'
import { FormMessage } from '../components/ui/Messages'
import { PageLoader } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { toApiError } from '../services/apiError'
import { getReturnPath } from '../utils/returnPath'
import {
  collectErrors,
  focusFirstError,
  validateEmail,
  type FormErrors,
} from '../utils/validation'

type Field = 'email' | 'password'

export function LoginPage() {
  useDocumentTitle('Sign in')
  const { status, login, sessionExpired } = useAuth()
  const location = useLocation()
  const [errors, setErrors] = useState<FormErrors<Field>>({})
  const [isBusy, setIsBusy] = useState(false)

  if (status === 'authenticated') return <Navigate to={getReturnPath(location.state)} replace />
  if (status === 'loading') return <PageLoader label="Checking your account" />

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = event.currentTarget
    const values = new FormData(form)
    const email = String(values.get('email')).trim()
    const password = String(values.get('password'))

    const found = collectErrors<Field>({
      email: validateEmail(email),
      password: password ? undefined : 'Enter your password.',
    })
    setErrors(found)
    if (Object.keys(found).length > 0) {
      focusFirstError(form)
      return
    }

    setIsBusy(true)
    try {
      await login(email, password)
    } catch (error) {
      setErrors({ form: `${toApiError(error).message.replace(/\.$/, '')}.` })
      setIsBusy(false)
    }
  }

  return (
    <AuthPanel
      title="Sign in"
      intro={
        sessionExpired
          ? 'Your session has expired. Sign in again to pick up where you left off.'
          : undefined
      }
      footer={
        <>
          New here?{' '}
          <Link
            to="/register"
            state={location.state}
            className="font-semibold text-lilac underline underline-offset-4 hover:text-paper"
          >
            Create an account
          </Link>
        </>
      }
    >
      <form noValidate onSubmit={submit} className="space-y-5">
        {errors.form && <FormMessage>{errors.form}</FormMessage>}
        <TextField
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          error={errors.email}
          required
        />
        <TextField
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          error={errors.password}
          required
        />
        <Button type="submit" isBusy={isBusy} className="w-full">
          Sign in
        </Button>
      </form>
    </AuthPanel>
  )
}
