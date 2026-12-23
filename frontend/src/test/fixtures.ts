import type {
  CatalogItemRead,
  CatalogItemSummary,
  CategoryRead,
  RepositoryRead,
} from '../api/catalog'

export function summary(overrides: Partial<CatalogItemSummary> = {}): CatalogItemSummary {
  return {
    id: 'a1',
    kind: 'agent',
    name: 'bug-hunter',
    description: 'Finds bugs in pull requests.',
    category: 'bug-hunting',
    tags: [],
    tool: 'claude-code',
    model_family: 'claude',
    model: 'sonnet',
    repo_full_name: 'acme/tools',
    path: '.claude/agents/bug-hunter.md',
    html_url: 'https://github.com/acme/tools/blob/sha/.claude/agents/bug-hunter.md',
    indexed_at: '2026-12-01T00:00:00Z',
    last_activity_at: null,
    model_families: [overrides.model_family ?? 'claude'],
    variants: [],
    ...overrides,
  }
}

export function detail(overrides: Partial<CatalogItemRead> = {}): CatalogItemRead {
  return {
    ...summary(),
    commit_sha: 'sha',
    frontmatter: { name: 'bug-hunter', model: 'sonnet' },
    body: '# Bug hunter\n\nYou hunt bugs.',
    ...overrides,
  }
}

/** An agentic workflow found in `.github/workflows/`, run by Claude on new issues. */
export function workflowDetail(overrides: Partial<CatalogItemRead> = {}): CatalogItemRead {
  return detail({
    id: 'w1',
    kind: 'workflow',
    name: 'Issue Triage',
    description: 'Labels new issues.',
    category: 'issue-triage',
    tool: 'github-agentic-workflows',
    model_family: 'claude',
    model: 'claude',
    model_families: ['claude'],
    path: '.github/workflows/issue-triage.md',
    html_url: 'https://github.com/acme/tools/blob/sha/.github/workflows/issue-triage.md',
    frontmatter: { on: 'issues: types: opened', engine: 'claude' },
    body: '# Issue Triage\n\nLabel the issue.',
    workflow: {
      triggers: ['issues', 'schedule'],
      schedules: ['daily'],
      engine: 'claude',
      tools: ['github'],
      safe_outputs: ['add-labels'],
      permissions: { issues: 'read' },
    },
    ...overrides,
  })
}

export const repository: RepositoryRead = {
  full_name: 'acme/tools',
  owner: 'acme',
  name: 'tools',
  description: 'Handy agents',
  html_url: 'https://github.com/acme/tools',
  default_branch: 'main',
  stars: 42,
  language: 'Python',
  topics: [],
  commit_sha: 'sha',
  skills_count: 0,
  agents_count: 2,
  workflows_count: 0,
  indexed_at: '2026-12-01T00:00:00Z',
}

/** A category that is not divided into sub-categories, unless given some. */
export function category(slug: string, overrides: Partial<CategoryRead> = {}): CategoryRead {
  return { slug, name: slug, count: 1, subcategories: [], ...overrides }
}

/** The testing category: 6 items in two sub-categories and `general`. */
export function testingCategory(): CategoryRead {
  return category('testing', {
    name: 'Testing',
    count: 6,
    subcategories: [
      { slug: 'unit-tests-tdd', name: 'Unit tests & TDD', count: 3 },
      { slug: 'qa', name: 'QA', count: 1 },
      { slug: 'general', name: 'General', count: 2 },
    ],
  })
}
