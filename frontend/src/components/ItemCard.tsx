import { Link } from 'react-router'

import type { CatalogItemSummary } from '../api/catalog'
import { repositoryUrl } from '../lib/catalog'
import { FavoriteButton } from './FavoriteButton'
import { ModelBadges } from './ModelBadges'
import { StaleNotice } from './StaleNotice'
import { WorkflowTriggerBadges } from './WorkflowTriggerBadges'

export function ItemCard({ item }: Readonly<{ item: CatalogItemSummary }>) {
  return (
    <article className="card surface surface--interactive">
      <h3 className="card__title">
        <Link to={repositoryUrl(item)} className="card__link">
          {item.name}
        </Link>
      </h3>
      <div className="card__favorite">
        <FavoriteButton kind={item.kind} id={item.id} name={item.name} />
      </div>
      <p className="card__repo">{item.repo_full_name}</p>
      {item.description && <p className="card__description">{item.description}</p>}
      <div className="card__chips">
        <ModelBadges {...item} />
        {item.workflow && <WorkflowTriggerBadges workflow={item.workflow} />}
        <StaleNotice lastActivityAt={item.last_activity_at} variant="badge" />
      </div>
    </article>
  )
}
