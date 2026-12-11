interface RepositoryItemsToggleProps {
  open: boolean
  label: string
  controls: string
  onToggle: () => void
}

/** On narrow screens, shows or hides the project's item list above the selected item. */
export function RepositoryItemsToggle({
  open,
  label,
  controls,
  onToggle,
}: Readonly<RepositoryItemsToggleProps>) {
  return (
    <button
      type="button"
      className="btn repo-list-toggle"
      aria-expanded={open}
      aria-controls={controls}
      onClick={onToggle}
    >
      {label}
      <svg
        className="repo-list-toggle__chevron"
        viewBox="0 0 16 16"
        aria-hidden="true"
        focusable="false"
      >
        <path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.5" />
      </svg>
    </button>
  )
}
