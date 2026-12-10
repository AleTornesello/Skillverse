interface FiltersTriggerProps {
  open: boolean
  count: number
  controls: string
  onToggle: () => void
}

/** Opens and closes the advanced filters; while closed, a badge counts the filters applied. */
export function FiltersTrigger({ open, count, controls, onToggle }: Readonly<FiltersTriggerProps>) {
  const showBadge = !open && count > 0
  return (
    <button
      type="button"
      className="btn filters-trigger"
      aria-expanded={open}
      aria-controls={controls}
      onClick={onToggle}
    >
      <svg
        className="filters-trigger__icon"
        viewBox="0 0 24 24"
        aria-hidden="true"
        focusable="false"
      >
        <path
          d="M4 6h16M7 12h10M10 18h4"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
      </svg>
      Filters
      {showBadge && (
        <span className="filters-trigger__badge">
          {count}
          <span className="visually-hidden">
            {count === 1 ? ' filter applied' : ' filters applied'}
          </span>
        </span>
      )}
      <svg
        className="filters-trigger__chevron"
        viewBox="0 0 16 16"
        aria-hidden="true"
        focusable="false"
      >
        <path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.5" />
      </svg>
    </button>
  )
}
