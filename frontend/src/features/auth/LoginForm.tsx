import { useId, useState, type SubmitEvent } from 'react'

import { useLogin } from '../../api/auth'
import { formErrorMessage } from './formError'

/** Username and password sign-in. Calls `onSignedIn` once the session is set. */
export function LoginForm({ onSignedIn }: Readonly<{ onSignedIn: () => void }>) {
  const id = useId()
  const login = useLogin()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    login.mutate({ username, password }, { onSuccess: onSignedIn })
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
          value={username}
          onChange={(event) => {
            setUsername(event.target.value)
          }}
        />
      </div>
      <div className="auth-form__field">
        <label htmlFor={`${id}-password`}>Password</label>
        <input
          id={`${id}-password`}
          className="input"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(event) => {
            setPassword(event.target.value)
          }}
        />
      </div>
      {login.isError && (
        <p className="state--inline state--error" role="alert">
          {formErrorMessage(login.error)}
        </p>
      )}
      <button type="submit" className="btn btn--primary" disabled={login.isPending}>
        {login.isPending ? 'Signing in…' : 'Sign in'}
      </button>
    </form>
  )
}
