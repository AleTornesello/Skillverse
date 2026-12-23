import { Link } from 'react-router'

import type { CategoryRead } from '../api/catalog'
import { categoryColorProps } from '../lib/categoryColor'
import { CategoryIcon } from './CategoryIcon'
import { CategoryLabel } from './CategoryLabel'

interface CategoryTileProps {
  category: CategoryRead
  /** Such as "12 skills". */
  count: string
  to: string
}

/** A category without sub-categories: one link to its items. */
export function CategoryTile({ category, count, to }: Readonly<CategoryTileProps>) {
  return (
    <Link className="category-tile category-color" {...categoryColorProps(category.slug)} to={to}>
      <CategoryIcon slug={category.slug} />
      <CategoryLabel name={category.name} count={count} />
    </Link>
  )
}
