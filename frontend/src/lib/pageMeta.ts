import type { CatalogItemSummary, ItemKind, RepositoryRead } from '../api/catalog'
import { categoryLabel, KIND_LABELS, PATH_BY_KIND, repositoryUrl } from './catalog'

// Titles and descriptions of each page, for the browser tab, search engines and link previews.
// Keep them in sync with backend/app/services/page_meta.py, which gives the same tags to link
// preview crawlers (they do not run JavaScript), and with the defaults in index.html.

export const SITE_NAME = 'Skillverse'

/** Title (without the site name, as Open Graph wants it), description and canonical path. */
export interface PageMeta {
  title: string
  description: string
  path: string
}

// WhatsApp shows two lines of description and search engines about 160 characters.
const MAX_DESCRIPTION = 160

/** One line of text, cut at a word boundary to fit a preview. */
export function plainDescription(text: string): string {
  const line = text.replace(/\s+/g, ' ').trim()
  if (line.length <= MAX_DESCRIPTION) return line
  const cut = line
    .slice(0, MAX_DESCRIPTION - 1)
    // Whitespace is already collapsed to single spaces.
    .replace(/ \S*$/, '')
    .replace(/[ ,.;:]+$/, '')
  return `${cut}…`
}

// Where each kind runs, for the description of its listing page.
const KIND_TOOLS: Record<ItemKind, string> = {
  agent: 'Claude Code, Copilot, Cursor and more',
  skill: 'Claude Code, Copilot, Cursor and more',
  workflow: 'GitHub Actions, with Copilot, Claude, Codex or Gemini',
}

/** `a`, `a and b`, `a, b and c`. */
function joinWords(words: string[]): string {
  const rest = words.slice(0, -1)
  const last = words.at(-1) ?? ''
  return rest.length > 0 ? `${rest.join(', ')} and ${last}` : last
}

function counted(n: number, kind: ItemKind): string {
  const labels = KIND_LABELS[kind]
  return `${String(n)} ${(n === 1 ? labels.singular : labels.plural).toLowerCase()}`
}

export const HOME_META: PageMeta = {
  title: 'Discover AI agents and skills from GitHub',
  description:
    'Discover AI agents, skills and agentic workflows published on GitHub: browse by category, ' +
    'compare models and tools, and install them in one click.',
  path: '/',
}

export const STATS_META: PageMeta = {
  title: 'Platform stats',
  description: plainDescription(
    'How many AI agents, skills and agentic workflows Skillverse indexes from GitHub: top ' +
      'categories, models, tools, languages and the most starred repositories.',
  ),
  path: '/stats',
}

export const LOGIN_META: PageMeta = {
  title: 'Sign in',
  description: 'Sign in to Skillverse with a username and password or a social account.',
  path: '/login',
}

export const PRIVACY_META: PageMeta = {
  title: 'Privacy policy',
  description: 'What personal data Skillverse processes, why, and your rights under the GDPR.',
  path: '/privacy',
}

export const TERMS_META: PageMeta = {
  title: 'Terms of use',
  description: 'The terms for using Skillverse, a directory of AI agents and skills on GitHub.',
  path: '/terms',
}

export const ACCOUNT_META: PageMeta = {
  title: 'Your account',
  description: 'Manage your Skillverse account.',
  path: '/account',
}

export const INDEX_JOBS_META: PageMeta = {
  title: 'Index jobs',
  description: 'Every GitHub scan Skillverse has run.',
  path: '/admin/index-jobs',
}

export const SCAN_QUERIES_META: PageMeta = {
  title: 'Queries',
  description: 'The GitHub searches Skillverse scans run.',
  path: '/admin/scan-queries',
}

export const REPORTS_META: PageMeta = {
  title: 'Reports',
  description: 'Problems visitors reported with agents, skills and workflows.',
  path: '/admin/reports',
}

export const REGISTER_META: PageMeta = {
  title: 'Create an account',
  description: 'Create a Skillverse account with a username and password or a social account.',
  path: '/register',
}

export function kindMeta(kind: ItemKind): PageMeta {
  const { singular, plural } = KIND_LABELS[kind]
  return {
    title: `AI ${plural.toLowerCase()} by category`,
    description: plainDescription(
      `Browse open-source AI ${plural.toLowerCase()} published on GitHub, grouped by category. ` +
        `Find the right ${singular.toLowerCase()} for ${KIND_TOOLS[kind]}.`,
    ),
    path: `/${PATH_BY_KIND[kind]}`,
  }
}

export function categoryMeta(kind: ItemKind, slug: string, total?: number): PageMeta {
  const name = categoryLabel(slug)
  const plural = KIND_LABELS[kind].plural.toLowerCase()
  const found = total ? counted(total, kind) : plural
  return {
    title: `${name} ${plural}`,
    description: plainDescription(
      `Browse ${found} for ${name} published on GitHub, on Skillverse.`,
    ),
    path: `/${PATH_BY_KIND[kind]}/categories/${encodeURIComponent(slug)}`,
  }
}

/** The project page, or the one item it shows. */
export function repositoryMeta(
  repository: RepositoryRead,
  item:
    Pick<CatalogItemSummary, 'id' | 'kind' | 'name' | 'description' | 'repo_full_name'> | undefined,
): PageMeta {
  const fullName = repository.full_name
  if (item) {
    const singular = KIND_LABELS[item.kind].singular
    return {
      title: `${item.name} · ${singular.toLowerCase()} in ${fullName}`,
      description: plainDescription(
        item.description || `${singular} ${item.name} from ${fullName}, on Skillverse.`,
      ),
      path: repositoryUrl(item),
    }
  }
  const contents = joinWords(
    (
      [
        ['agent', repository.agents_count],
        ['skill', repository.skills_count],
        ['workflow', repository.workflows_count],
      ] as const
    )
      .filter(([, count]) => count > 0)
      .map(([kind, count]) => counted(count, kind)),
  )
  const summary = `${contents || 'AI agents and skills'} from ${fullName}, on Skillverse.`
  const about = repository.description?.trim()
  return {
    title: fullName,
    description: plainDescription(about ? `${about} · ${summary}` : summary),
    path: `/repositories/${fullName}`,
  }
}
