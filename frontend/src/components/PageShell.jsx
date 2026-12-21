import { Link } from "react-router-dom";

export function PageShell({ title, children }) {
  return (
    <>
      <header className="app-header">
        <Link to="/login" className="app-brand">
          Lektik
        </Link>
      </header>
      <main className="app-shell">
        <h1>{title}</h1>
        {children}
      </main>
    </>
  );
}
