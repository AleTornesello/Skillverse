import { Link, NavLink, Outlet } from 'react-router'

import { UserMenu } from '../features/auth/UserMenu'
import { BrandMark } from './BrandMark'
import { MAIN_NAV } from '../lib/navigation'
import { LastScan } from './LastScan'
import { MobileNav } from './MobileNav'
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
            {MAIN_NAV.map((link) => (
              <NavLink key={link.to} to={link.to}>
                {link.label}
              </NavLink>
            ))}
          </nav>
          <MobileNav />
          <LastScan />
          <ThemeToggle />
          <UserMenu />
        </div>
      </header>
      <Outlet />
      <footer className="footer">
        <p>Skillverse indexes public GitHub repositories. Content belongs to its authors.</p>
        <nav aria-label="Legal" className="footer__links">
          <Link to="/privacy">Privacy policy</Link>
          <Link to="/terms">Terms of use</Link>
        </nav>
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
