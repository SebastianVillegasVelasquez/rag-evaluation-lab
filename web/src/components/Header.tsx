import './Header.css'

import { Link, NavLink } from 'react-router'

export function Header() {
  return (
    <header className="header wrap">
      <Link className="header-name" to="/">
        RAG System
      </Link>
      <nav className="header-links label" aria-label="Main">
        <NavLink to="/ask">Ask</NavLink>
        <NavLink to="/lab">Lab</NavLink>
        <NavLink to="/ingest">Ingest</NavLink>
        <NavLink to="/overview">Overview</NavLink>
      </nav>
    </header>
  )
}
