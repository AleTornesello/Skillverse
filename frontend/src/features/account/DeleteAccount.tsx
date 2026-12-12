import { useId, useState, type SubmitEvent } from 'react'

import { useDeleteAccount, type UserRead } from '../../api/auth'

interface DeleteAccountProps {
  user: UserRead
  onDeleted: () => void
}

/** Erases the account once the user has typed their username to confirm. */
export function DeleteAccount({ user, onDeleted }: Readonly<DeleteAccountProps>) {
  const id = useId()
  const deleteAccount = useDeleteAccount()
  const [confirmation, setConfirmation] = useState('')
  const confirmed = confirmation.trim().toLowerCase() === user.username.toLowerCase()

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (confirmed) deleteAccount.mutate(undefined, { onSuccess: onDeleted })
  }

  return (
    <section className="account-section account-section--danger surface" aria-labelledby={id}>
      <h2 id={id} className="account-section__title">
        Delete account
      </h2>
      <p className="account-section__text">
        This permanently erases your account and signs you out on every device. It cannot be undone.
        Browsing Skillverse never needs an account, so you can keep using it.
      </p>
      <form className="auth-form" onSubmit={submit}>
        <div className="auth-form__field">
          <label htmlFor={`${id}-confirm`}>
            Type <strong>{user.username}</strong> to confirm
          </label>
          <input
            id={`${id}-confirm`}
            className="input"
            autoComplete="off"
            autoCapitalize="none"
            spellCheck={false}
            value={confirmation}
            onChange={(event) => {
              setConfirmation(event.target.value)
            }}
          />
        </div>
        {deleteAccount.isError && (
          <p className="state--inline state--error" role="alert">
            Could not delete the account. Please try again.
          </p>
        )}
        <button
          type="submit"
          className="btn btn--danger"
          disabled={!confirmed || deleteAccount.isPending}
        >
          {deleteAccount.isPending ? 'Deleting…' : 'Delete my account'}
        </button>
      </form>
    </section>
  )
}
