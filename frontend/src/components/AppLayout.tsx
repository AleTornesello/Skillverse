import { Link, Outlet } from 'react-router'

export function AppLayout() {
  return (
    <>
      <header className="topbar">
        <Link to="/" className="topbar__brand">
          Skillverse
        </Link>
        <nav aria-label="Main">
          <Link to="/agents">Agents</Link>
          <Link to="/skills">Skills</Link>
        </nav>
      </header>
      <Outlet />
    </>
  )
}
