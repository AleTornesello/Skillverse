import { useHealth } from '../api/health'

export function ApiStatus() {
  const { isPending, isError } = useHealth()

  let state: 'checking' | 'online' | 'offline'
  let label: string
  if (isPending) {
    state = 'checking'
    label = 'Checking API status…'
  } else if (isError) {
    state = 'offline'
    label = 'API is unreachable'
  } else {
    state = 'online'
    label = 'API is online'
  }

  return (
    <p className="api-status" data-state={state} role="status">
      <span className="status-dot" data-state={state} aria-hidden="true" />
      {label}
    </p>
  )
}
