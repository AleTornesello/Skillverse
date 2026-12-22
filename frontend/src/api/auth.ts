import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback } from 'react'

import { API_BASE_URL, ApiError, apiDelete, apiGet, apiPost } from './client'
import type { components } from './schema'

export type UserRead = components['schemas']['UserRead']
export type UserCreate = components['schemas']['UserCreate']
export type Permission = components['schemas']['Permission']
export type LoginRequest = components['schemas']['LoginRequest']
export type AuthProviderRead = components['schemas']['AuthProviderRead']
export type AuthProvidersRead = components['schemas']['AuthProvidersRead']

export const CURRENT_USER_KEY = ['auth', 'me'] as const

/** The signed-in user, or `null` for anonymous visitors (signing in is optional). */
export function useCurrentUser() {
  return useQuery({
    queryKey: CURRENT_USER_KEY,
    queryFn: async ({ signal }): Promise<UserRead | null> => {
      try {
        return await apiGet<UserRead>('/api/v1/auth/me', signal)
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null
        throw error
      }
    },
    staleTime: 5 * 60_000,
    retry: false,
  })
}

/** Social sign-in providers configured on the server (e.g. Google). */
export function useAuthProviders() {
  return useQuery({
    queryKey: ['auth', 'providers'],
    queryFn: ({ signal }) => apiGet<AuthProvidersRead>('/api/v1/auth/providers', signal),
    staleTime: Infinity,
    retry: false,
  })
}

function useSignedIn() {
  const queryClient = useQueryClient()
  return (user: UserRead) => {
    queryClient.setQueryData(CURRENT_USER_KEY, user)
  }
}

export function useLogin() {
  const onSuccess = useSignedIn()
  return useMutation({
    mutationFn: (data: LoginRequest) => apiPost<UserRead>('/api/v1/auth/login', data),
    onSuccess,
  })
}

export function useRegister() {
  const onSuccess = useSignedIn()
  return useMutation({
    mutationFn: (data: UserCreate) => apiPost<UserRead>('/api/v1/auth/register', data),
    onSuccess,
  })
}

export function useLogout() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => apiPost<undefined>('/api/v1/auth/logout'),
    onSuccess: () => {
      queryClient.setQueryData(CURRENT_USER_KEY, null)
    },
  })
}

/**
 * Erases the signed-in user's account and signs them out everywhere. Cannot be undone.
 *
 * The cached user is not cleared here: the caller leaves the user-only page first (see
 * `useSignedOut`), or its `RequireAuth` guard would send the visitor to the sign-in page.
 */
export function useDeleteAccount() {
  return useMutation({ mutationFn: () => apiDelete('/api/v1/auth/me') })
}

/** Forgets the signed-in user in the client (after the session ended on the server). */
export function useSignedOut() {
  const queryClient = useQueryClient()
  return useCallback(() => {
    queryClient.setQueryData(CURRENT_USER_KEY, null)
  }, [queryClient])
}

/**
 * Where to send the browser (a full navigation, not a fetch) to sign in with `provider`, coming
 * back to `next` afterwards.
 */
export function oauthStartUrl(provider: AuthProviderRead, next: string): string {
  return `${API_BASE_URL}${provider.authorize_url}?${new URLSearchParams({ next }).toString()}`
}
