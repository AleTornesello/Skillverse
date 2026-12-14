import { useLocation, useNavigate } from 'react-router'

import type { ItemKind } from '../api/catalog'
import { ApiError } from '../api/client'
import { favoriteKey, useFavoriteIds, useToggleFavorite } from '../api/favorites'
import { loginPath } from '../lib/auth'
import { HeartIcon } from './HeartIcon'

interface FavoriteButtonProps {
  kind: ItemKind
  id: string
  /** The item's name, so the button says which item it saves. */
  name: string
  /** `icon` shows the heart only (cards); `labelled` also says what a click does (detail page). */
  variant?: 'icon' | 'labelled'
}

function errorMessage(error: Error | null): string | null {
  if (!error) return null
  if (error instanceof ApiError && error.code === 'favorites_limit_reached') return error.message
  return 'Could not update your favorites. Please try again.'
}

/**
 * Saves an item as a favorite, or removes it. Anonymous visitors are sent to sign in first, and
 * come back to the same page afterwards.
 */
export function FavoriteButton({
  kind,
  id,
  name,
  variant = 'icon',
}: Readonly<FavoriteButtonProps>) {
  const navigate = useNavigate()
  const location = useLocation()
  const { ids, isSignedIn } = useFavoriteIds()
  const toggle = useToggleFavorite()
  const favorite = ids.has(favoriteKey(kind, id))
  const label = favorite ? `Remove ${name} from favorites` : `Add ${name} to favorites`
  const error = errorMessage(toggle.error)

  function onClick() {
    if (!isSignedIn) {
      void navigate(loginPath(`${location.pathname}${location.search}`))
      return
    }
    toggle.mutate({ kind, id, favorite: !favorite })
  }

  return (
    <span className={`favorite favorite--${variant}`}>
      <button
        type="button"
        className={`favorite__button${favorite ? ' favorite__button--on' : ''}`}
        aria-label={variant === 'icon' ? label : undefined}
        title={isSignedIn ? label : `${label} (sign in first)`}
        onClick={onClick}
      >
        <HeartIcon filled={favorite} />
        {variant === 'labelled' && (
          <span>{favorite ? 'Remove from favorites' : 'Add to favorites'}</span>
        )}
      </button>
      {error && (
        <span className="visually-hidden" role="alert">
          {error}
        </span>
      )}
    </span>
  )
}
