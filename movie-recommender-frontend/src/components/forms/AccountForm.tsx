import { useState, type FormEvent } from 'react'
import { useAuth } from '../../hooks/useAuth'
import { useToast } from '../../hooks/useToast'
import { hasStatus, toApiError } from '../../services/apiError'
import { updateProfile } from '../../services/userService'
import type { User } from '../../types/user'
import {
  collectErrors,
  errorsFromApi,
  focusFirstError,
  validateEmail,
  validateUsername,
  type FormErrors,
} from '../../utils/validation'
import { Button } from '../ui/Button'
import { FormMessage } from '../ui/Messages'
import { TextField } from './TextField'

const FIELDS = ['email', 'username'] as const
type Field = (typeof FIELDS)[number]

export function AccountForm({ user }: { user: User }) {
  const { setUser } = useAuth()
  const { showToast } = useToast()
  const [email, setEmail] = useState(user.email)
  const [username, setUsername] = useState(user.username)
  const [errors, setErrors] = useState<FormErrors<Field>>({})
  const [isBusy, setIsBusy] = useState(false)
  const isChanged = email.trim() !== user.email || username.trim() !== user.username

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = event.currentTarget
    const input = { email: email.trim(), username: username.trim() }
    const found = collectErrors<Field>({
      email: validateEmail(input.email),
      username: validateUsername(input.username),
    })
    setErrors(found)
    if (Object.keys(found).length > 0) {
      focusFirstError(form)
      return
    }

    setIsBusy(true)
    try {
      const saved = await updateProfile(input)
      setUser(saved)
      // The API stores the email in lower case.
      setEmail(saved.email)
      setUsername(saved.username)
      showToast({ message: 'Saved your account details' })
    } catch (error) {
      if (!hasStatus(error, 401)) {
        setErrors(errorsFromApi(toApiError(error), FIELDS))
        focusFirstError(form)
      }
    } finally {
      setIsBusy(false)
    }
  }

  return (
    <form noValidate onSubmit={submit} className="space-y-5">
      {errors.form && <FormMessage>{errors.form}</FormMessage>}
      <TextField
        label="Email"
        name="email"
        type="email"
        autoComplete="email"
        value={email}
        onChange={(event) => setEmail(event.target.value)}
        error={errors.email}
        required
      />
      <TextField
        label="Username"
        name="username"
        autoComplete="username"
        autoCapitalize="none"
        spellCheck={false}
        value={username}
        onChange={(event) => setUsername(event.target.value)}
        error={errors.username}
        required
      />
      <Button type="submit" isBusy={isBusy} disabled={!isChanged}>
        Save details
      </Button>
    </form>
  )
}
