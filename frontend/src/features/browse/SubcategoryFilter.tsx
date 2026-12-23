import type { CategoryRead } from '../../api/catalog'
import { SubcategoryChip } from '../../components/SubcategoryChip'
import { categoryColorProps } from '../../lib/categoryColor'
import { type BrowseFilters, filtersToParams } from '../../lib/filters'

interface SubcategoryFilterProps {
  /** The category on screen, with the counts for the current filters. */
  category: CategoryRead | undefined
  filters: BrowseFilters
}

/** Links that narrow a category's items to one of its sub-categories, keeping the filters. */
export function SubcategoryFilter({ category, filters }: Readonly<SubcategoryFilterProps>) {
  if (category === undefined || category.subcategories.length === 0) return null
  const linkTo = (sub?: string) => `?${filtersToParams({ ...filters, sub }).toString()}`
  return (
    <nav
      className="subcategory-filter category-color"
      {...categoryColorProps(category.slug)}
      aria-label="Sub-categories"
    >
      <ul className="subcategories">
        <li>
          <SubcategoryChip
            name="All"
            count={category.count}
            to={linkTo()}
            current={filters.sub === undefined}
          />
        </li>
        {category.subcategories.map(({ slug, name, count }) => (
          <li key={slug}>
            <SubcategoryChip
              name={name}
              count={count}
              to={linkTo(slug)}
              current={filters.sub === slug}
            />
          </li>
        ))}
      </ul>
    </nav>
  )
}
