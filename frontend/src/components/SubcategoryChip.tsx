import { Link } from 'react-router'

interface SubcategoryChipProps {
  name: string
  count: number
  to: string
  /** Whether the items it links to are the ones on screen. */
  current?: boolean
}

/** Link to the items of a sub-category, in the color of the category around it. */
export function SubcategoryChip({
  name,
  count,
  to,
  current = false,
}: Readonly<SubcategoryChipProps>) {
  return (
    <Link className="subcategory-chip" to={to} aria-current={current ? 'true' : undefined}>
      {name} <span className="subcategory-chip__count">{count}</span>
    </Link>
  )
}
