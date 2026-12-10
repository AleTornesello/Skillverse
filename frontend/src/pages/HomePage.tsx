import { Link } from 'react-router'

import { ApiStatus } from '../components/ApiStatus'

export function HomePage() {
  return (
    <main className="home">
      <section className="hero" aria-labelledby="hero-title">
        <p className="pill">
          <span className="pill__tag">Index</span>
          Agents and skills from public GitHub repositories
        </p>
        <h1 id="hero-title" className="hero__title">
          Welcome to <span className="text-gradient">Skillverse</span>
        </h1>
        <p className="hero__tagline">
          Discover and browse AI agents and skills published in public GitHub repositories.
        </p>
        <div className="hero__actions">
          <Link to="/agents" className="btn btn--primary btn--lg">
            Explore agents
          </Link>
          <Link to="/skills" className="btn btn--lg">
            Browse skills
          </Link>
        </div>
        <ApiStatus />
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
        </div>
      </section>
    </main>
  )
}
