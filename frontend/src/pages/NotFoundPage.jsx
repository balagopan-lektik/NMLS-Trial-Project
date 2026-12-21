import { Link } from "react-router-dom";
import { PageShell } from "../components/PageShell.jsx";

export function NotFoundPage() {
  return (
    <PageShell title="Page not found">
      <Link
        to="/login"
        className="font-semibold text-accent-foreground hover:underline"
      >
        Return to login
      </Link>
    </PageShell>
  );
}
