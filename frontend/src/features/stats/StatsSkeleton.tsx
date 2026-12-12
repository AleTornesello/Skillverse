import { Skeleton } from '../../components/Skeleton'

/** Placeholders shaped like the stats page while it loads. */
export function StatsSkeleton() {
  return (
    <output className="skeleton-region">
      <span className="visually-hidden">Loading stats…</span>
      <div aria-hidden="true">
        <div className="stats-tiles">
          {['agents', 'skills', 'workflows', 'repositories'].map((key) => (
            <div key={key} className="stat-tile surface">
              <Skeleton width="6rem" />
              <Skeleton width="5rem" height="2.25rem" />
              <Skeleton width="8rem" />
            </div>
          ))}
        </div>
        <div className="stats-grid">
          {['a', 'b', 'c', 'd'].map((key) => (
            <div key={key} className="stats-panel surface">
              <Skeleton width="10rem" height="1.25rem" />
              {['1', '2', '3', '4', '5'].map((row) => (
                <Skeleton key={row} height="1.5rem" />
              ))}
            </div>
          ))}
        </div>
      </div>
    </output>
  )
}
