import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { AuthPanel } from '../components/forms/AuthPanel'
import { TextField } from '../components/forms/TextField'
import { Button } from '../components/ui/Button'
import { FormMessage } from '../components/ui/Messages'
import { PageLoader } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { useToast } from '../hooks/useToast'
import { toApiError } from '../services/apiError'
import { getReturnPath } from '../utils/returnPath'
import {
  collectErrors,
  errorsFromApi,
  focusFirstError,
  validateEmail,
  validateNewPassword,
  validateUsername,
  type FormErrors,
} from '../utils/validation'

const FIELDS = ['email', 'username', 'password'] as const
type Field = (typeof FIELDS)[number]

export function RegisterPage() {
  useDocumentTitle('Create account')
  const { status, register, login } = useAuth()
  const { showToast } = useToast()
  const navigate = useNavigate()
  const location = useLocation()
  const [errors, setErrors] = useState<FormErrors<Field>>({})
  const [isBusy, setIsBusy] = useState(false)
  const [isNewMember, setIsNewMember] = useState(false)

  if (status === 'authenticated') {
    return isNewMember ? (
      <Navigate to="/onboarding" replace state={location.state} />
    ) : (
      <Navigate to={getReturnPath(location.state)} replace />
    )
  }
  if (status === 'loading') return <PageLoader label="Checking your account" />

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = event.currentTarget
    const values = new FormData(form)
    const email = String(values.get('email')).trim()
    const username = String(values.get('username')).trim()
    const password = String(values.get('password'))

    const found = collectErrors<Field>({
      email: validateEmail(email),
      username: validateUsername(username),
      password: validateNewPassword(password),
    })
    setErrors(found)
    if (Object.keys(found).length > 0) {
      focusFirstError(form)
      return
    }

    setIsBusy(true)
    try {
      await register({ email, username, password })
    } catch (error) {
      setErrors(errorsFromApi(toApiError(error), FIELDS))
      setIsBusy(false)
      focusFirstError(form)
      return
    }

    // The account exists from here on, so a failed sign-in must not offer to register again.
    setIsNewMember(true)
    try {
      await login(email, password)
    } catch {
      showToast({ message: 'Your account is ready. Sign in to continue.' })
      navigate('/login', { replace: true, state: location.state })
    }
  }

  return (
    <AuthPanel
      title="Create your account"
      footer={
        <>
          Already have an account?{' '}
          <Link
            to="/login"
            state={location.state}
            className="font-semibold text-lilac underline underline-offset-4 hover:text-paper"
          >
            Sign in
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
          label="Username"
          name="username"
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          hint="3 to 50 letters, numbers, dots, hyphens or underscores."
          error={errors.username}
          required
        />
        <TextField
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          hint="At least 8 characters."
          error={errors.password}
          required
        />
        <Button type="submit" isBusy={isBusy} className="w-full">
          Create account
        </Button>
      </form>
    </AuthPanel>
  )
}
