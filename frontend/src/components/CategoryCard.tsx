import { useId, useState } from 'react'
import { Link } from 'react-router'

import type { CategoryRead } from '../api/catalog'
import { categoryColorProps } from '../lib/categoryColor'
import { useMediaQuery } from '../lib/useMediaQuery'
import { CategoryIcon } from './CategoryIcon'
import { CategoryLabel } from './CategoryLabel'
import { SubcategoryChip } from './SubcategoryChip'

interface CategoryCardProps {
  category: CategoryRead
  /** Such as "12 skills". */
  count: string
  /** Where the category's items are, or those of one of its sub-categories. */
  linkTo: (subcategory?: string) => string
}

/** Same width as the phone rules of `.category-grid` in index.css. */
const PHONE = '(max-width: 40rem)'

/**
 * A category and its sub-categories. On phones it is collapsed to its header until tapped, which
 * keeps the list of categories short; there, "All" takes the place of the header's link.
 */
export function CategoryCard({ category, count, linkTo }: Readonly<CategoryCardProps>) {
  const collapsible = useMediaQuery(PHONE)
  const [open, setOpen] = useState(false)
  const listId = useId()
  const header = (
    <>
      <CategoryIcon slug={category.slug} />
      <CategoryLabel name={category.name} count={count} />
      <svg
        className="category-card__chevron"
        viewBox="0 0 16 16"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        <path d="m6 3.5 4.5 4.5L6 12.5" />
      </svg>
    </>
  )
  return (
    <article className="category-card category-color" {...categoryColorProps(category.slug)}>
      {collapsible ? (
        <button
          type="button"
          className="category-card__header"
          aria-expanded={open}
          aria-controls={listId}
          onClick={() => {
            setOpen(!open)
          }}
        >
          {header}
        </button>
      ) : (
        <Link className="category-card__header" to={linkTo()}>
          {header}
        </Link>
      )}
      <ul
        id={listId}
        className="subcategories"
        aria-label={`${category.name} sub-categories`}
        hidden={collapsible && !open}
      >
        {collapsible && (
          <li>
            <SubcategoryChip name="All" count={category.count} to={linkTo()} />
          </li>
        )}
        {category.subcategories.map((subcategory) => (
          <li key={subcategory.slug}>
            <SubcategoryChip
              name={subcategory.name}
              count={subcategory.count}
              to={linkTo(subcategory.slug)}
            />
          </li>
        ))}
      </ul>
    </article>
  )
}
