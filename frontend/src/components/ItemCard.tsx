import { Link } from 'react-router'

import type { CatalogItemSummary } from '../api/catalog'
import { repositoryUrl } from '../lib/catalog'
import { ModelBadges } from './ModelBadges'

export function ItemCard({ item }: Readonly<{ item: CatalogItemSummary }>) {
  return (
    <article className="card surface surface--interactive">
      <h3 className="card__title">
        <Link to={repositoryUrl(item)} className="card__link">
          {item.name}
        </Link>
      </h3>
      <p className="card__repo">{item.repo_full_name}</p>
      {item.description && <p className="card__description">{item.description}</p>}
      <ModelBadges model_family={item.model_family} model={item.model} tool={item.tool} />
    </article>
  )
}
