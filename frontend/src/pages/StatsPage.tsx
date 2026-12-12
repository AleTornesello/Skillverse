import type { PlatformStatsRead } from '../api/stats'
import { usePlatformStats } from '../api/stats'
import { BrowseHeader } from '../components/BrowseHeader'
import { QueryState } from '../components/QueryState'
import { BarList } from '../features/stats/BarList'
import { GrowthChart } from '../features/stats/GrowthChart'
import { RepositoryList } from '../features/stats/RepositoryList'
import { StatTile } from '../features/stats/StatTile'
import { StatsSkeleton } from '../features/stats/StatsSkeleton'
import { KIND_LABELS, MODEL_FAMILY_LABELS, PATH_BY_KIND, TOOL_LABELS } from '../lib/catalog'
import { STATS_META } from '../lib/pageMeta'
import { formatShare, plural } from '../lib/stats'
import { usePageMeta } from '../lib/usePageMeta'
import { engineLabel } from '../lib/workflows'

const ACTIVITY_WINDOWS = [
  ['last_7_days', 'Last 7 days'],
  ['last_30_days', 'Last 30 days'],
  ['last_90_days', 'Last 90 days'],
  ['last_365_days', 'Last 12 months'],
] as const

function StatsContent({ stats }: Readonly<{ stats: PlatformStatsRead }>) {
  const total = stats.items_total
  return (
    <div className="stats">
      <section aria-label="Catalog size" className="stats-tiles">
        {stats.kinds.map((kind) => (
          <StatTile
            key={kind.kind}
            label={KIND_LABELS[kind.kind].plural}
            value={kind.count}
            detail={`in ${plural(kind.categories, 'category', 'categories')}`}
            to={`/${PATH_BY_KIND[kind.kind]}`}
          />
        ))}
        <StatTile
          label="Repositories"
          value={stats.repositories_total}
          detail={`by ${plural(stats.owners_total, 'publisher')}`}
        />
        <StatTile
          label="GitHub stars"
          value={stats.stars_total}
          detail="across those repositories"
        />
      </section>

      <section className="stats-panel surface" aria-labelledby="stats-growth-title">
        <h2 id="stats-growth-title" className="stats-panel__title">
          Catalog growth
        </h2>
        <p className="stats-panel__description">
          Agents, skills and workflows in the catalog, week by week, counted from when Skillverse
          first indexed them. Items removed since are not counted.
        </p>
        <GrowthChart points={stats.growth} />
      </section>

      <section className="stats-activity surface" aria-labelledby="stats-activity-title">
        <h2 id="stats-activity-title" className="stats-panel__title">
          Recently updated
        </h2>
        <p className="stats-panel__description">
          Items whose files changed on GitHub, out of {plural(total, 'item')}.
        </p>
        <dl className="stats-activity__list">
          {ACTIVITY_WINDOWS.map(([key, label]) => (
            <div key={key} className="stats-activity__entry">
              <dt>{label}</dt>
              <dd>
                <span className="stats-activity__value">
                  {stats.activity[key].toLocaleString('en')}
                </span>
                <span className="stats-activity__share">
                  {formatShare(stats.activity[key], total)}
                </span>
              </dd>
            </div>
          ))}
        </dl>
      </section>

      <div className="stats-grid">
        <BarList
          title="Top categories"
          description="Agents, skills and workflows in each category."
          total={total}
          entries={stats.top_categories.map((category) => ({
            key: category.slug,
            label: category.name,
            count: category.count,
          }))}
        />
        <BarList
          title="AI models"
          description="Items written for each model family (some target several)."
          total={total}
          entries={stats.model_families.map((entry) => ({
            key: entry.model_family,
            label: MODEL_FAMILY_LABELS[entry.model_family],
            count: entry.count,
          }))}
        />
        <BarList
          title="Coding tools"
          description="Items with a version for each tool (some ship for several)."
          total={total}
          entries={stats.tools.map((entry) => ({
            key: entry.tool,
            label: TOOL_LABELS[entry.tool],
            count: entry.count,
          }))}
        />
      </div>

      <div className="stats-grid stats-grid--pair">
        <BarList
          title="Repository languages"
          description="Main language of the repositories, as GitHub detects it."
          total={stats.repositories_total}
          entries={stats.languages.map((entry) => ({
            key: entry.name,
            label: entry.name,
            count: entry.count,
          }))}
        />
        <BarList
          title="Workflow engines"
          description="The AI engine each agentic workflow runs on."
          emptyLabel="No agentic workflows indexed yet."
          entries={stats.workflow_engines.map((entry) => ({
            key: entry.name,
            label: engineLabel(entry.name),
            count: entry.count,
          }))}
        />
      </div>

      <div className="stats-grid stats-grid--pair">
        <RepositoryList
          title="Most starred repositories"
          description="Indexed repositories with the most GitHub stars."
          repositories={stats.most_starred_repositories}
        />
        <RepositoryList
          title="Largest collections"
          description="Repositories holding the most agents, skills and workflows."
          repositories={stats.largest_repositories}
        />
      </div>
    </div>
  )
}

/** Public numbers about what Skillverse has indexed. */
export function StatsPage() {
  usePageMeta(STATS_META)
  const stats = usePlatformStats()

  return (
    <main className="page">
      <BrowseHeader
        crumbs={[{ label: 'Home', to: '/' }, { label: 'Stats' }]}
        title="Platform stats"
      />
      <p className="page__lead">
        What Skillverse has found so far in public GitHub repositories. Identical copies of an item
        in one repository count once.
      </p>
      <QueryState
        isPending={stats.isPending}
        error={stats.error}
        isEmpty={stats.data?.items_total === 0}
        emptyLabel="Nothing has been indexed yet. Check back after the next scan."
        skeleton={<StatsSkeleton />}
      >
        {stats.data && <StatsContent stats={stats.data} />}
      </QueryState>
    </main>
  )
}
