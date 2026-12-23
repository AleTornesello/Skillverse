import type { CatalogItemSummary, CategoryRead, ItemKind, ModelFamily, Tool } from '../api/catalog'

export type KindPath = 'skills' | 'agents' | 'workflows'

export const KIND_BY_PATH: Record<KindPath, ItemKind> = {
  skills: 'skill',
  agents: 'agent',
  workflows: 'workflow',
}
export const PATH_BY_KIND: Record<ItemKind, KindPath> = {
  skill: 'skills',
  agent: 'agents',
  workflow: 'workflows',
}
/** `short` names the kind where space is tight, such as the top bar and the project tabs. */
export const KIND_LABELS: Record<ItemKind, { singular: string; plural: string; short: string }> = {
  skill: { singular: 'Skill', plural: 'Skills', short: 'Skills' },
  agent: { singular: 'Agent', plural: 'Agents', short: 'Agents' },
  workflow: { singular: 'Agentic workflow', plural: 'Agentic workflows', short: 'Workflows' },
}

export function kindFromPath(value: string | undefined): ItemKind | undefined {
  return Object.hasOwn(KIND_BY_PATH, String(value)) ? KIND_BY_PATH[value as KindPath] : undefined
}

export const MODEL_FAMILY_LABELS: Record<ModelFamily, string> = {
  claude: 'Claude',
  gpt: 'GPT',
  gemini: 'Gemini',
  deepseek: 'DeepSeek',
  qwen: 'Qwen',
  llama: 'Llama',
  mistral: 'Mistral',
  grok: 'Grok',
  copilot: 'Copilot',
  cursor: 'Cursor',
  opencode: 'opencode',
  qoder: 'Qoder',
  antigravity: 'Antigravity',
  unknown: 'Unspecified model',
}

export const MODEL_FAMILIES = Object.keys(MODEL_FAMILY_LABELS) as ModelFamily[]

export function parseModelFamily(value: string | null): ModelFamily | undefined {
  return MODEL_FAMILIES.find((family) => family === value)
}

export const TOOL_LABELS: Record<Tool, string> = {
  'claude-code': 'Claude Code',
  codex: 'Codex',
  'gemini-cli': 'Gemini CLI',
  'github-copilot': 'GitHub Copilot',
  cursor: 'Cursor',
  opencode: 'opencode',
  qoder: 'Qoder',
  antigravity: 'Google Antigravity',
  windsurf: 'Windsurf',
  'github-agentic-workflows': 'GitHub Agentic Workflows',
  unknown: 'Unknown tool',
}

/**
 * The model family a tool ships with. A tool chip is redundant next to its own family's chip, so
 * the two merge into one. Mirrors the indexer's tool-to-family rules; Windsurf has no family.
 */
export const TOOL_MODEL_FAMILY: Partial<Record<Tool, ModelFamily>> = {
  'claude-code': 'claude',
  codex: 'gpt',
  'gemini-cli': 'gemini',
  'github-copilot': 'copilot',
  cursor: 'cursor',
  opencode: 'opencode',
  qoder: 'qoder',
  antigravity: 'antigravity',
}

const ACRONYMS = new Set(['ai', 'api', 'cd', 'ci', 'llm', 'qa', 'seo', 'sql', 'ui', 'ux'])

/** Fallback label for a category slug when the API's display name is not at hand. */
export function categoryLabel(slug: string): string {
  const words = slug
    .split('-')
    .filter(Boolean)
    .map((word) => (ACRONYMS.has(word) ? word.toUpperCase() : word))
  const [first, ...rest] = words
  if (first === undefined) return slug
  return [first.charAt(0).toUpperCase() + first.slice(1), ...rest].join(' ')
}

export interface CategoryGroup {
  category: string
  items: CatalogItemSummary[]
}

/** Groups items by category, keeping the API order (category, then name). */
export function groupByCategory(items: CatalogItemSummary[]): CategoryGroup[] {
  const groups = new Map<string, CatalogItemSummary[]>()
  for (const item of items) {
    const group = groups.get(item.category)
    if (group) group.push(item)
    else groups.set(item.category, [item])
  }
  return [...groups].map(([category, groupItems]) => ({ category, items: groupItems }))
}

export function repositoryUrl(item: Pick<CatalogItemSummary, 'repo_full_name' | 'kind' | 'id'>) {
  const params = new URLSearchParams({ kind: item.kind, item: item.id })
  return `/repositories/${item.repo_full_name}?${params.toString()}`
}

const UNCATEGORIZED = 'uncategorized'
/** Sub-category of the items that fit no other one in their category. */
const GENERAL = 'general'

/**
 * Splits categories into those divided into sub-categories and the others, each with the largest
 * first. Uncategorized items come last. A category whose items all fall in `general` has nothing
 * to divide.
 */
export function splitCategories(categories: CategoryRead[]) {
  const ranked = categories.toSorted(
    (a, b) =>
      Number(a.slug === UNCATEGORIZED) - Number(b.slug === UNCATEGORIZED) || b.count - a.count,
  )
  const isDivided = (category: CategoryRead) =>
    category.subcategories.some(({ slug }) => slug !== GENERAL)
  return {
    divided: ranked.filter(isDivided),
    whole: ranked.filter((category) => !isDivided(category)),
  }
}
