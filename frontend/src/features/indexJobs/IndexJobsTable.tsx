import type { IndexJobDetailRead } from '../../api/indexJobs'
import { IndexJobRows } from './IndexJobRows'

/** Scans with their outcome and counts, one per row. */
export function IndexJobsTable({ jobs }: Readonly<{ jobs: IndexJobDetailRead[] }>) {
  return (
    // Focusable, so the keyboard can scroll it sideways on narrow screens.
    <section className="index-jobs surface" aria-label="Index jobs" tabIndex={0}>
      <table>
        <thead>
          <tr>
            <th scope="col" rowSpan={2}>
              Started
            </th>
            <th scope="col" rowSpan={2}>
              Status
            </th>
            <th scope="col" rowSpan={2}>
              Duration
            </th>
            <th scope="colgroup" colSpan={5}>
              Repositories
            </th>
            <th scope="colgroup" colSpan={2}>
              Items
            </th>
          </tr>
          <tr>
            <th scope="col">Found</th>
            <th scope="col">Indexed</th>
            <th scope="col">Unchanged</th>
            <th scope="col">Failed</th>
            <th scope="col">Left for next</th>
            <th scope="col">Saved</th>
            <th scope="col">Removed</th>
          </tr>
        </thead>
        <tbody>
          {jobs.map((job) => (
            <IndexJobRows key={job.id} job={job} />
          ))}
        </tbody>
      </table>
    </section>
  )
}
