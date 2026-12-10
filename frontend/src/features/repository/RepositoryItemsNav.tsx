import { Link } from 'react-router'

import type { CatalogItemSummary } from '../../api/catalog'
import { ModelChip } from '../../components/ModelChip'
import { categoryLabel, groupByCategory, repositoryUrl } from '../../lib/catalog'

interface RepositoryItemsNavProps {
  items: CatalogItemSummary[]
  selectedId: string | undefined
  label: string
}

/** The other skills/agents of the repository, grouped by category. */
export function RepositoryItemsNav({
  items,
  selectedId,
  label,
}: Readonly<RepositoryItemsNavProps>) {
  return (
    <nav className="repo-nav" aria-label={label}>
      {groupByCategory(items).map((group) => (
        <section key={group.category} className="repo-nav__group">
          <h3 className="repo-nav__category">{categoryLabel(group.category)}</h3>
          <ul>
            {group.items.map((item) => (
              <li key={item.id}>
                <Link
                  to={repositoryUrl(item)}
                  aria-current={item.id === selectedId ? 'page' : undefined}
                  replace
                >
                  <span className="repo-nav__name">{item.name}</span>
                  <span className="repo-nav__models">
                    {item.variants.length > 0
                      ? item.variants.map((variant) => (
                          <ModelChip key={variant.path} family={variant.model_family} />
                        ))
                      : item.model_families.map((family) => (
                          <ModelChip key={family} family={family} />
                        ))}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </nav>
  )
}
