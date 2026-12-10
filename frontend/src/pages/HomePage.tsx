import { Link } from 'react-router'

import { ApiStatus } from '../components/ApiStatus'

export function HomePage() {
  return (
    <main className="home">
      <h1>Welcome to Skillverse</h1>
      <p className="home__tagline">
        Discover and browse AI agents and skills published in public GitHub repositories.
      </p>
      <h2 className="visually-hidden">What do you want to browse?</h2>
      <div className="kind-picker">
        <Link to="/agents" className="kind-picker__option">
          <span className="kind-picker__title">Agents</span>
          <span className="kind-picker__text">
            Sub-agents with their own role and instructions, ready to drop into your tool.
          </span>
        </Link>
        <Link to="/skills" className="kind-picker__option">
          <span className="kind-picker__title">Skills</span>
          <span className="kind-picker__text">
            Packaged know-how (SKILL.md) that teaches a model how to do a specific task.
          </span>
        </Link>
      </div>
      <ApiStatus />
    </main>
  )
}
