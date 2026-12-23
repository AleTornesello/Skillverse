import type { CSSProperties } from 'react'

/** OKLCH hue of each category, ~13° apart around the wheel so no two share a color. */
const HUES: Readonly<Record<string, number>> = {
  media: 0,
  marketing: 13,
  security: 26,
  'version-control': 39,
  debugging: 52,
  games: 65,
  performance: 78,
  productivity: 91,
  'developer-tools': 104,
  business: 117,
  science: 130,
  testing: 143,
  'code-quality': 156,
  'product-management': 169,
  research: 182,
  data: 195,
  frontend: 208,
  infrastructure: 221,
  documentation: 234,
  backend: 247,
  architecture: 260,
  mobile: 273,
  'agent-workflows': 286,
  'ai-engineering': 299,
  'programming-languages': 312,
  writing: 325,
  design: 338,
}

/**
 * Props that give an element (with the `category-color` class) its category's color. The theme
 * sets lightness and chroma, so one hue reads well in dark and light. Categories without a hue,
 * such as `uncategorized`, are neutral.
 */
export function categoryColorProps(slug: string): {
  style?: CSSProperties
  'data-neutral'?: ''
} {
  const hue = Object.hasOwn(HUES, slug) ? HUES[slug] : undefined
  if (hue === undefined) return { 'data-neutral': '' }
  return { style: { '--category-hue': hue } as CSSProperties }
}
