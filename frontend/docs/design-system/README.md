# Skillverse design system

A dark-first, high-contrast style with gradient glows, built on plain CSS custom properties.
No UI library: everything lives in `src/styles/` and is consumed through class names.

## Files

| File                        | Contents                                                          |
| --------------------------- | ----------------------------------------------------------------- |
| `src/styles/tokens.css`     | Palette primitives (`--sv-*`) and semantic tokens per theme       |
| `src/styles/base.css`       | Element defaults: typography, links, focus ring, reduced motion   |
| `src/styles/components.css` | Reusable primitives (buttons, surfaces, badges, tabs, …)          |
| `src/index.css`             | App shell and page layouts, built only from tokens and primitives |

## Tokens

Components use **semantic tokens only**, never primitives, so both themes come for free.

- **Color:** `--color-bg`, `--color-bg-inset`, `--color-surface`, `--color-surface-solid`,
  `--color-surface-hover`, `--color-border`, `--color-border-strong`, `--color-text`,
  `--color-text-muted`, `--color-text-subtle`, `--color-accent`, `--color-accent-strong`,
  `--color-accent-soft`, `--color-link`, `--color-success`, `--color-danger`, `--color-warning`,
  `--color-focus-ring`
- **Effects:** `--gradient-brand` (violet → cyan → magenta), `--gradient-button`, `--glow-1..3`,
  `--shadow-sm`, `--shadow-md`, `--shadow-glow`
- **Type:** `--font-sans`, `--font-mono`, `--text-xs` … `--text-3xl`, `--text-display`,
  `--weight-*`, `--leading-*`, `--tracking-*`
- **Spacing:** `--space-1` … `--space-24` (4px grid)
- **Radii:** `--radius-sm`, `--radius-md`, `--radius-lg`, `--radius-xl`, `--radius-full`
- **Motion:** `--ease-out`, `--duration-fast`, `--duration-base`

## Primitives

| Class                                              | Use                                                        |
| -------------------------------------------------- | ---------------------------------------------------------- |
| `.btn`, `.btn--primary`, `.btn--ghost`, `.btn--lg` | Buttons and button-styled links                            |
| `.surface`, `.surface--interactive`                | Bordered translucent card; interactive adds the hover glow |
| `.badge`, `.badge--accent`, `.badges`              | Small labels, e.g. model and tool                          |
| `.pill`, `.pill__tag`                              | Announcement pill in heroes                                |
| `.eyebrow`                                         | Uppercase label above a heading                            |
| `.text-gradient`                                   | Brand gradient on text                                     |
| `.field`, `.select`                                | Labelled form controls                                     |
| `.segmented`, `.segmented__option`                 | Segmented control (theme toggle)                           |
| `.tabs`, `.tabs__tab`                              | Tab bar; current tab via `aria-current="page"`             |
| `.breadcrumb`                                      | Use the `Breadcrumb` component                             |
| `.state`, `.state--error`, `.state--inline`        | Loading, empty and error messages                          |
| `.status-dot[data-state]`                          | `online` / `offline` / neutral indicator                   |

## Themes

`data-theme="dark" | "light"` on `<html>` selects the theme. An inline script in `index.html` sets
it before first paint from the saved choice (`localStorage['skillverse-theme']`) or the system
preference. `ThemeToggle` (System / Light / Dark) updates it; "System" clears the saved choice and
follows OS changes live. Logic lives in `src/lib/theme.ts` and `src/lib/useTheme.ts`.

## Adding a component

1. Use semantic tokens only; if one is missing, add it to **both** theme blocks in `tokens.css`.
2. Put reusable styles in `components.css`, page layout in `index.css`.
3. Check it in both themes, with keyboard focus visible.

## Screenshots

| Dark                                | Light                                 |
| ----------------------------------- | ------------------------------------- |
| ![Home, dark](home-dark.webp)       | ![Home, light](home-light.webp)       |
| ![Agents, dark](items-dark.webp)    | ![Agents, light](items-light.webp)    |
| ![Project, dark](project-dark.webp) | ![Project, light](project-light.webp) |
