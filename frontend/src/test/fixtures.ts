import type { CatalogItemRead, CatalogItemSummary, RepositoryRead } from '../api/catalog'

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
  indexed_at: '2026-12-01T00:00:00Z',
}
