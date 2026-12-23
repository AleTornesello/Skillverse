import type { ReactNode } from 'react'

import { categoryColorProps } from '../lib/categoryColor'

/** Neutral glyph for `uncategorized` and for any category this list does not know yet. */
const UNCATEGORIZED = (
  <>
    <rect x="4" y="4" width="6.5" height="6.5" rx="1.5" />
    <rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5" />
    <rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5" />
    <rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5" />
  </>
)

/** Children of a 24×24 stroke-only SVG drawn in `currentColor`, per category. */
const GLYPHS: Readonly<Record<string, ReactNode>> = {
  media: (
    <>
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <circle cx="8.5" cy="9.5" r="1.5" />
      <path d="m21 15-4.5-4.5L7 20" />
    </>
  ),
  marketing: (
    <>
      <path d="M3 10v4a1 1 0 0 0 1 1h2l5 4V5L6 9H4a1 1 0 0 0-1 1Z" />
      <path d="M15.5 8.5a5 5 0 0 1 0 7" />
      <path d="M18.5 5.5a9 9 0 0 1 0 13" />
    </>
  ),
  security: (
    <>
      <path d="M12 3 19 6v5c0 4.5-3 8.3-7 10-4-1.7-7-5.5-7-10V6l7-3Z" />
      <circle cx="12" cy="10.5" r="1.5" />
      <path d="M12 12v3" />
    </>
  ),
  'version-control': (
    <>
      <circle cx="6" cy="5.5" r="2.25" />
      <circle cx="6" cy="18.5" r="2.25" />
      <circle cx="18" cy="7.5" r="2.25" />
      <path d="M6 7.75v8.5" />
      <path d="M18 9.75c0 4.5-4 5.5-8 6.25-1.6.3-2.7.8-3.4 1.5" />
    </>
  ),
  debugging: (
    <>
      <rect x="8" y="7" width="8" height="13" rx="4" />
      <path d="M9.5 7.5a2.5 2.5 0 0 1 5 0" />
      <path d="M12 11v9" />
      <path d="M4 13.5h4M16 13.5h4M5 8.5l3 2M19 8.5l-3 2M5 19l3-2M19 19l-3-2" />
    </>
  ),
  games: (
    <>
      <path d="M6.5 7h11a4.5 4.5 0 0 1 4.5 4.5v2a3.5 3.5 0 0 1-6.3 2.1L14.5 14h-5l-1.2 1.6A3.5 3.5 0 0 1 2 13.5v-2A4.5 4.5 0 0 1 6.5 7Z" />
      <path d="M7.5 9.5v3M6 11h3" />
      <path d="M15.5 10.5h.01M17.5 12h.01" />
    </>
  ),
  performance: (
    <>
      <path d="M4.2 17.5a9 9 0 1 1 15.6 0" />
      <path d="m12 14 4-4.5" />
      <circle cx="12" cy="14" r="1.25" />
    </>
  ),
  productivity: <path d="M13 2.5 4.5 13.5H11l-1 8 8.5-11H12l1-8Z" />,
  'developer-tools': (
    <>
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <path d="m7 9 3 3-3 3" />
      <path d="M12.5 15H17" />
    </>
  ),
  business: (
    <>
      <rect x="3" y="7" width="18" height="13" rx="2" />
      <path d="M9 7V5a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 5v2" />
      <path d="M3 13h18" />
    </>
  ),
  science: (
    <>
      <circle cx="12" cy="12" r="1.25" />
      <ellipse cx="12" cy="12" rx="9.5" ry="3.75" />
      <ellipse cx="12" cy="12" rx="9.5" ry="3.75" transform="rotate(60 12 12)" />
      <ellipse cx="12" cy="12" rx="9.5" ry="3.75" transform="rotate(120 12 12)" />
    </>
  ),
  testing: (
    <>
      <path d="M9 3h6" />
      <path d="M10 3v6.5l-5.2 8.9A1.7 1.7 0 0 0 6.3 21h11.4a1.7 1.7 0 0 0 1.5-2.6L14 9.5V3" />
      <path d="M7.3 15h9.4" />
    </>
  ),
  'code-quality': (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="m8 12.5 2.75 2.75L16 9.75" />
    </>
  ),
  'product-management': (
    <>
      <rect x="3" y="3" width="18" height="18" rx="2" />
      <path d="M8 7v9M12 7v5M16 7v11" />
    </>
  ),
  research: (
    <>
      <circle cx="10.5" cy="10.5" r="6.5" />
      <path d="m20 20-4.9-4.9" />
    </>
  ),
  data: (
    <>
      <path d="M4 20h16" />
      <path d="M7 16.5V12M12 16.5V5.5M17 16.5V9" />
    </>
  ),
  frontend: (
    <>
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <path d="M3 8.5h18" />
      <path d="m10 12.5-2 2 2 2M14 12.5l2 2-2 2" />
    </>
  ),
  infrastructure: (
    <>
      <rect x="3.5" y="3.5" width="17" height="7" rx="1.75" />
      <rect x="3.5" y="13.5" width="17" height="7" rx="1.75" />
      <path d="M7.5 7h.01M7.5 17h.01M11 7h5.5M11 17h5.5" />
    </>
  ),
  documentation: (
    <>
      <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Z" />
      <path d="M14 3v5h5" />
      <path d="M9 13h6M9 17h6M9 9h2" />
    </>
  ),
  backend: (
    <>
      <ellipse cx="12" cy="5.5" rx="7" ry="2.5" />
      <path d="M5 5.5v13c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5v-13" />
      <path d="M5 12c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5" />
    </>
  ),
  architecture: (
    <>
      <path d="m12 3 9 4.75-9 4.75-9-4.75L12 3Z" />
      <path d="m3 12.25 9 4.75 9-4.75" />
      <path d="m3 16.5 9 4.75 9-4.75" />
    </>
  ),
  mobile: (
    <>
      <rect x="6.5" y="2.5" width="11" height="19" rx="2.5" />
      <path d="M11 18h2" />
    </>
  ),
  'agent-workflows': (
    <>
      <rect x="3" y="3" width="6" height="6" rx="1.5" />
      <rect x="3" y="15" width="6" height="6" rx="1.5" />
      <rect x="15" y="15" width="6" height="6" rx="1.5" />
      <path d="M6 9v6" />
      <path d="M9 6h5a4 4 0 0 1 4 4v5" />
    </>
  ),
  'ai-engineering': (
    <>
      <rect x="6.5" y="6.5" width="11" height="11" rx="2" />
      <path d="M10 3v3.5M14 3v3.5M10 17.5V21M14 17.5V21M3 10h3.5M3 14h3.5M17.5 10H21M17.5 14H21" />
      <path d="M12 9.5c.3 1.4.9 2.2 2.5 2.5-1.6.3-2.2 1.1-2.5 2.5-.3-1.4-.9-2.2-2.5-2.5 1.6-.3 2.2-1.1 2.5-2.5Z" />
    </>
  ),
  'programming-languages': (
    <>
      <path d="m8 7-5 5 5 5" />
      <path d="m16 7 5 5-5 5" />
      <path d="m13.5 4-3 16" />
    </>
  ),
  writing: (
    <>
      <path d="M4 20h4L18.8 9.2a2.8 2.8 0 0 0-4-4L4 16v4Z" />
      <path d="m13.5 6.5 4 4" />
    </>
  ),
  design: (
    <>
      <path d="M12 3a9 9 0 0 0 0 18c1.2 0 2-.8 2-1.9 0-.5-.2-.9-.5-1.3-.3-.4-.5-.8-.5-1.3 0-1.1.9-2 2-2h2a4 4 0 0 0 4-4C21 6.4 17 3 12 3Z" />
      <circle cx="7.5" cy="11.5" r="1.1" />
      <circle cx="9.5" cy="7.25" r="1.1" />
      <circle cx="14.5" cy="7.25" r="1.1" />
    </>
  ),
}

/** A category's icon: a white stroke glyph on a tile in the category's color. */
export function CategoryIcon({ slug }: Readonly<{ slug: string }>) {
  return (
    <span className="category-icon category-color" {...categoryColorProps(slug)} aria-hidden="true">
      <svg
        viewBox="0 0 24 24"
        width="24"
        height="24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        {GLYPHS[slug] ?? UNCATEGORIZED}
      </svg>
    </span>
  )
}
