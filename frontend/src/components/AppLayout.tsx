import { Link, NavLink, Outlet } from 'react-router'

import { UserMenu } from '../features/auth/UserMenu'
import { BrandMark } from './BrandMark'
import { LastScan } from './LastScan'
import { ScrollToTop } from './ScrollToTop'
import { ThemeToggle } from './ThemeToggle'

export function AppLayout() {
  return (
    <div className="app">
      <ScrollToTop />
      <div className="app__backdrop" aria-hidden="true" />
      <header className="topbar">
        <div className="topbar__inner">
          <Link to="/" className="topbar__brand">
            <BrandMark />
            <span>Skillverse</span>
          </Link>
          <nav aria-label="Main" className="topbar__nav">
            <NavLink to="/agents">Agents</NavLink>
            <NavLink to="/skills">Skills</NavLink>
            <NavLink to="/workflows">Workflows</NavLink>
          </nav>
          <LastScan />
          <ThemeToggle />
          <UserMenu />
        </div>
      </header>
      <Outlet />
      <footer className="footer">
        <p>Skillverse indexes public GitHub repositories. Content belongs to its authors.</p>
        <p>
          Made with{' '}
          <span role="img" aria-label="love">
            🩷
          </span>{' '}
          by{' '}
          <a href="https://github.com/AleTornesello" target="_blank" rel="noreferrer noopener">
            Alessandro Tornesello
          </a>
        </p>
      </footer>
    </div>
  )
}
