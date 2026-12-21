import { Link } from "react-router-dom";
import { PageShell } from "../components/PageShell.jsx";

export function NotFoundPage() {
  return (
    <PageShell title="Page not found">
      <Link to="/login">Return to login</Link>
    </PageShell>
  );
}
