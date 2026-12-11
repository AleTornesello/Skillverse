import { Link } from 'react-router'

import type { CatalogItemSummary } from '../../api/catalog'
import { ModelChipStack } from '../../components/ModelChipStack'
import { WarningIcon } from '../../components/WarningIcon'
import { categoryLabel, groupByCategory, repositoryUrl } from '../../lib/catalog'
import { itemWarnings } from '../../lib/warnings'

interface RepositoryItemsNavProps {
  items: CatalogItemSummary[]
  selectedId: string | undefined
  label: string
  onSelect?: () => void
}

/** The other skills/agents of the repository, grouped by category. */
export function RepositoryItemsNav({
  items,
  selectedId,
  label,
  onSelect,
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
                  onClick={onSelect}
                >
                  <span className="repo-nav__name">{item.name}</span>
                  {itemWarnings(item).length > 0 && <WarningIcon label="Has warnings" />}
                  <ModelChipStack
                    chips={
                      item.variants.length > 0
                        ? item.variants.map((v) => ({ key: v.path, family: v.model_family }))
                        : item.model_families.map((family) => ({ key: family, family }))
                    }
                  />
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </nav>
  )
}
