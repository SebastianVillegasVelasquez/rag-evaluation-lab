import './Footer.css'

/** The licence of the manual asks to keep its copyright notice with the text. */
export function Footer() {
  return (
    <footer className="wrap caption">
      <div className="footer-line">
        <p>
          Source text: PostgreSQL 19 documentation, © 1996–2026 The PostgreSQL
          Global Development Group.
        </p>
        <a href="https://www.postgresql.org/docs/19/legalnotice.html">
          License notice
        </a>
      </div>
    </footer>
  )
}
