import { Link } from "react-router-dom";

export function ProfileFrame({ error, loading, onLogout, title, type, children }) {
  return (
    <main className="entity-profile">
      <Link className="profile-back" to="/dashboard">
        Back to entity directory
      </Link>
      <header className="profile-header">
        <p className="profile-kicker">{type}</p>
        <h1>{title}</h1>
      </header>
      {loading && <p role="status">Loading profile...</p>}
      {error && <p role="alert">{error}</p>}
      {children}
      <div className="profile-actions">
        <button className="app-button" onClick={onLogout} type="button">
          Log out
        </button>
      </div>
    </main>
  );
}
