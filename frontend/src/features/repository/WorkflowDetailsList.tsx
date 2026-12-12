import type { WorkflowDetails } from '../../api/catalog'
import { engineLabel, triggerLabels } from '../../lib/workflows'

function Chips({ values }: Readonly<{ values: string[] }>) {
  return (
    <ul className="workflow-details__chips">
      {values.map((value) => (
        <li key={value} className="badge">
          {value}
        </li>
      ))}
    </ul>
  )
}

/** How an agentic workflow runs: what starts it, its engine, tools, outputs and permissions. */
export function WorkflowDetailsList({ workflow }: Readonly<{ workflow: WorkflowDetails }>) {
  const triggers = triggerLabels(workflow)
  const tools = workflow.tools ?? []
  const outputs = workflow.safe_outputs ?? []
  const permissions = Object.entries(workflow.permissions ?? {}).map(
    ([scope, level]) => `${scope}: ${level}`,
  )
  return (
    <section aria-label="How the workflow runs">
      <dl className="workflow-details">
        <div>
          <dt>Runs on</dt>
          <dd>{triggers.length > 0 ? <Chips values={triggers} /> : 'Not stated'}</dd>
        </div>
        <div>
          <dt>AI engine</dt>
          <dd>{engineLabel(workflow.engine)}</dd>
        </div>
        {tools.length > 0 && (
          <div>
            <dt>Tools</dt>
            <dd>
              <Chips values={tools} />
            </dd>
          </div>
        )}
        {outputs.length > 0 && (
          <div>
            <dt>Can write back</dt>
            <dd>
              <Chips values={outputs} />
            </dd>
          </div>
        )}
        {permissions.length > 0 && (
          <div>
            <dt>Permissions</dt>
            <dd>
              <Chips values={permissions} />
            </dd>
          </div>
        )}
      </dl>
    </section>
  )
}
