import { ApiError } from '../../api/client'

/** What to tell the visitor when signing in or up fails. */
export function formErrorMessage(error: Error): string {
  if (error instanceof ApiError) {
    if (error.code === 'invalid_credentials') return 'Wrong username or password.'
    if (error.code === 'username_taken') return 'This username is already taken.'
    if (error.status === 422) return 'Please check the username and password.'
  }
  return 'Something went wrong. Please try again.'
}
