import { Link } from 'react-router'

import type { RepositoryStats } from '../../api/stats'
import { formatCount, plural } from '../../lib/stats'

interface RepositoryListProps {
  title: string
  description: string
  repositories: RepositoryStats[]
}

function itemsCount(repository: RepositoryStats): number {
  return repository.skills_count + repository.agents_count + repository.workflows_count
}

/** Ranked repositories with their stars and how many items they hold. */
export function RepositoryList({
  title,
  description,
  repositories,
}: Readonly<RepositoryListProps>) {
  return (
    <section className="stats-panel surface" aria-label={title}>
      <h2 className="stats-panel__title">{title}</h2>
      <p className="stats-panel__description">{description}</p>
      {repositories.length === 0 ? (
        <p className="stats-panel__empty">No repositories indexed yet.</p>
      ) : (
        <ol className="repo-rank">
          {repositories.map((repository) => (
            <li key={repository.full_name} className="repo-rank__row">
              <Link to={`/repositories/${repository.full_name}`} className="repo-rank__name">
                {repository.full_name}
              </Link>
              <span className="repo-rank__meta">
                <span className="repo-rank__stars">
                  <span aria-hidden="true">★</span> {formatCount(repository.stars)}
                  <span className="visually-hidden"> stars</span>
                </span>
                <span>{plural(itemsCount(repository), 'item')}</span>
              </span>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
