import { useId, useState, type SubmitEvent } from 'react'

import { useRegister } from '../../api/auth'
import { PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH, USERNAME_PATTERN } from '../../lib/auth'
import { formErrorMessage } from './formError'

/** Sign-up with a username and password. Calls `onSignedIn` once the account exists. */
export function RegisterForm({ onSignedIn }: Readonly<{ onSignedIn: () => void }>) {
  const id = useId()
  const register = useRegister()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [mismatch, setMismatch] = useState(false)

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (password !== confirmation) {
      setMismatch(true)
      return
    }
    setMismatch(false)
    register.mutate({ username: username.trim(), password }, { onSuccess: onSignedIn })
  }

  return (
    <form className="auth-form" onSubmit={submit}>
      <div className="auth-form__field">
        <label htmlFor={`${id}-username`}>Username</label>
        <input
          id={`${id}-username`}
          className="input"
          name="username"
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          required
          pattern={USERNAME_PATTERN}
          aria-describedby={`${id}-username-hint`}
          value={username}
          onChange={(event) => {
            setUsername(event.target.value)
          }}
        />
        <p id={`${id}-username-hint`} className="auth-form__hint">
          3 to 32 letters, digits, _ or -.
        </p>
      </div>
      <div className="auth-form__field">
        <label htmlFor={`${id}-password`}>Password</label>
        <input
          id={`${id}-password`}
          className="input"
          name="password"
          type="password"
          autoComplete="new-password"
          required
          minLength={PASSWORD_MIN_LENGTH}
          maxLength={PASSWORD_MAX_LENGTH}
          aria-describedby={`${id}-password-hint`}
          value={password}
          onChange={(event) => {
            setPassword(event.target.value)
          }}
        />
        <p id={`${id}-password-hint`} className="auth-form__hint">
          At least {PASSWORD_MIN_LENGTH} characters. There is no password reset yet, so keep it
          somewhere safe.
        </p>
      </div>
      <div className="auth-form__field">
        <label htmlFor={`${id}-confirmation`}>Confirm password</label>
        <input
          id={`${id}-confirmation`}
          className="input"
          name="confirmation"
          type="password"
          autoComplete="new-password"
          required
          aria-invalid={mismatch}
          value={confirmation}
          onChange={(event) => {
            setConfirmation(event.target.value)
          }}
        />
      </div>
      {mismatch && (
        <p className="state--inline state--error" role="alert">
          The passwords do not match.
        </p>
      )}
      {register.isError && (
        <p className="state--inline state--error" role="alert">
          {formErrorMessage(register.error)}
        </p>
      )}
      <button type="submit" className="btn btn--primary" disabled={register.isPending}>
        {register.isPending ? 'Creating account…' : 'Create account'}
      </button>
    </form>
  )
}
