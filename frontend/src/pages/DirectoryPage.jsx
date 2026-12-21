import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api.js";
import { PageShell } from "../components/PageShell.jsx";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useCurrentUserQuery, useLogoutMutation } from "../hooks/useAuth.js";

const individualRoles = new Set(["admin", "general", "individual"]);
const companyRoles = new Set(["admin", "general", "company"]);

export function DirectoryPage() {
  const navigate = useNavigate();
  const userQuery = useCurrentUserQuery();
  const entitiesQuery = useQuery({
    queryKey: ["entities"],
    queryFn: () => api.listEntities(),
    enabled: Boolean(userQuery.data),
  });
  const logoutMutation = useLogoutMutation();

  useEffect(() => {
    if (
      (userQuery.error instanceof ApiError &&
        userQuery.error.status === 401) ||
      (entitiesQuery.error instanceof ApiError &&
        entitiesQuery.error.status === 401)
    ) {
      navigate("/login", { replace: true });
    }
  }, [entitiesQuery.error, navigate, userQuery.error]);

  function logout() {
    logoutMutation.mutate();
  }

  const activeError =
    userQuery.error ?? entitiesQuery.error ?? logoutMutation.error;
  const isUnauthorized =
    activeError instanceof ApiError && activeError.status === 401;
  const user = userQuery.data;
  const entities = entitiesQuery.data;

  if (activeError && !isUnauthorized) {
    return (
      <PageShell title="Entity directory">
        <Alert variant="destructive">
          <AlertDescription>{activeError.message}</AlertDescription>
        </Alert>
        <Button onClick={logout} type="button">
          Log out
        </Button>
      </PageShell>
    );
  }
  if (!user || !entities) {
    return (
      <PageShell title="Entity directory">
        <p role="status" className="text-sm text-muted-foreground">
          Loading directory...
        </p>
      </PageShell>
    );
  }

  return (
    <PageShell title="Entity directory">
      <div className="flex flex-wrap items-center gap-2">
        <p className="text-sm text-muted-foreground">
          You are logged in with {user.role}.
        </p>
        <Badge variant="secondary">{user.role}</Badge>
      </div>
      {individualRoles.has(user.role) && (
        <section aria-labelledby="individuals-heading" className="space-y-2">
          <h2
            id="individuals-heading"
            className="text-lg font-semibold text-primary"
          >
            Individuals
          </h2>
          {entities.individuals.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No individuals found.
            </p>
          ) : (
            <ul className="space-y-1.5 pl-5 list-disc">
              {entities.individuals.map((individual) => (
                <li key={individual.id}>
                  <Link
                    to={`/individuals/${encodeURIComponent(individual.id)}`}
                    className="font-semibold text-accent-foreground hover:underline"
                  >
                    {individual.display_name || "Unnamed individual"} (NMLS ID:{" "}
                    {individual.nmls_id})
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
      {companyRoles.has(user.role) && (
        <section aria-labelledby="companies-heading" className="space-y-2">
          <h2
            id="companies-heading"
            className="text-lg font-semibold text-primary"
          >
            Companies
          </h2>
          {entities.companies.length === 0 ? (
            <p className="text-sm text-muted-foreground">No companies found.</p>
          ) : (
            <ul className="space-y-1.5 pl-5 list-disc">
              {entities.companies.map((company) => (
                <li key={company.id}>
                  <Link
                    to={`/companies/${encodeURIComponent(company.id)}`}
                    className="font-semibold text-accent-foreground hover:underline"
                  >
                    {company.legal_name} (NMLS ID: {company.nmls_id})
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
      <Button onClick={logout} type="button">
        Log out
      </Button>
    </PageShell>
  );
}
