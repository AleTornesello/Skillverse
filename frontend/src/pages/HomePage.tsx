import { Link } from 'react-router'

import { HOME_META } from '../lib/pageMeta'
import { usePageMeta } from '../lib/usePageMeta'

export function HomePage() {
  usePageMeta(HOME_META)
  return (
    <main className="home">
      <section className="hero" aria-labelledby="hero-title">
        <h1 id="hero-title" className="hero__title">
          Welcome to <span className="text-gradient">Skillverse</span>
        </h1>
        <p className="hero__tagline">
          Discover and browse AI agents, skills and agentic workflows published in public GitHub
          repositories.
        </p>
        <div className="hero__actions">
          <Link to="/agents" className="btn btn--primary btn--lg">
            Explore agents
          </Link>
          <Link to="/skills" className="btn btn--lg">
            Browse skills
          </Link>
        </div>
      </section>
      <section className="kind-section" aria-labelledby="kind-picker-title">
        <h2 id="kind-picker-title" className="visually-hidden">
          What do you want to browse?
        </h2>
        <div className="kind-picker">
          <Link to="/agents" className="kind-picker__option surface surface--interactive">
            <span className="kind-picker__icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6">
                <rect x="4" y="7" width="16" height="12" rx="3" />
                <path d="M12 3v4M9 12h.01M15 12h.01M9.5 15.5h5" strokeLinecap="round" />
              </svg>
            </span>
            <span className="kind-picker__title">Agents</span>
            <span className="kind-picker__text">
              Sub-agents with their own role and instructions, ready to drop into your tool.
            </span>
            <span className="kind-picker__cta" aria-hidden="true">
              Browse agents →
            </span>
          </Link>
          <Link to="/skills" className="kind-picker__option surface surface--interactive">
            <span className="kind-picker__icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6">
                <path
                  d="M12 3l2.2 5.3L20 9l-4.4 3.8L17 18.5 12 15.6 7 18.5l1.4-5.7L4 9l5.8-.7z"
                  strokeLinejoin="round"
                />
              </svg>
            </span>
            <span className="kind-picker__title">Skills</span>
            <span className="kind-picker__text">
              Packaged know-how (SKILL.md) that teaches a model how to do a specific task.
            </span>
            <span className="kind-picker__cta" aria-hidden="true">
              Browse skills →
            </span>
          </Link>
          <Link to="/workflows" className="kind-picker__option surface surface--interactive">
            <span className="kind-picker__icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6">
                <circle cx="6" cy="6" r="2.5" />
                <circle cx="6" cy="18" r="2.5" />
                <circle cx="18" cy="12" r="2.5" />
                <path d="M6 8.5v7M8.5 6H12a3 3 0 0 1 3 3v.5M15 14.5v.5a3 3 0 0 1-3 3H8.5" />
              </svg>
            </span>
            <span className="kind-picker__title">Workflows</span>
            <span className="kind-picker__text">
              GitHub Agentic Workflows: plain-language automations that an AI agent runs in GitHub
              Actions.
            </span>
            <span className="kind-picker__cta" aria-hidden="true">
              Browse workflows →
            </span>
          </Link>
        </div>
        <p className="home__stats-link">
          Curious how big the catalog is? <Link to="/stats">See the platform stats</Link>
        </p>
      </section>
    </main>
  )
}
