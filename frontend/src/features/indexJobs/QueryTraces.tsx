import type { QueryTrace } from '../../api/indexJobs'
import { QueryTraceRow } from './QueryTraceRow'
import { summarizeTraces } from './statusLabels'

/** What each query of a scan did, folded under a summary of their states. */
export function QueryTraces({ traces }: Readonly<{ traces: QueryTrace[] }>) {
  return (
    <details className="query-traces">
      <summary>{summarizeTraces(traces)}</summary>
      <div className="query-traces__panel">
        <table>
          <thead>
            <tr>
              <th scope="col">Query</th>
              <th scope="col">State</th>
              <th scope="col">Started</th>
              <th scope="col">Duration</th>
              <th scope="col">Pages read</th>
              <th scope="col">Matches on GitHub</th>
              <th scope="col">New repositories</th>
            </tr>
          </thead>
          <tbody>
            {traces.map((trace) => (
              <QueryTraceRow key={trace.query} trace={trace} />
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
