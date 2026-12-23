interface CategoryLabelProps {
  name: string
  /** Such as "12 skills". */
  count: string
}

/** Name and item count of a category, next to its icon. */
export function CategoryLabel({ name, count }: Readonly<CategoryLabelProps>) {
  return (
    <span className="category-label">
      <span className="category-label__name">{name}</span>{' '}
      <span className="category-label__count">{count}</span>
    </span>
  )
}
