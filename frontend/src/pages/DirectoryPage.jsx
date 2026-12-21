import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api.js";
import { PageShell } from "../components/PageShell.jsx";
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
        <p role="alert">{activeError.message}</p>
        <button className="app-button" onClick={logout} type="button">
          Log out
        </button>
      </PageShell>
    );
  }
  if (!user || !entities) {
    return (
      <PageShell title="Entity directory">
        <p role="status">Loading directory...</p>
      </PageShell>
    );
  }

  return (
    <PageShell title="Entity directory">
      <p>You are logged in with {user.role}.</p>
      {individualRoles.has(user.role) && (
        <section aria-labelledby="individuals-heading">
          <h2 id="individuals-heading">Individuals</h2>
          {entities.individuals.length === 0 ? (
            <p>No individuals found.</p>
          ) : (
            <ul>
              {entities.individuals.map((individual) => (
                <li key={individual.id}>
                  <Link to={`/individuals/${encodeURIComponent(individual.id)}`}>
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
        <section aria-labelledby="companies-heading">
          <h2 id="companies-heading">Companies</h2>
          {entities.companies.length === 0 ? (
            <p>No companies found.</p>
          ) : (
            <ul>
              {entities.companies.map((company) => (
                <li key={company.id}>
                  <Link to={`/companies/${encodeURIComponent(company.id)}`}>
                    {company.legal_name} (NMLS ID: {company.nmls_id})
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
      <button className="app-button" onClick={logout} type="button">
        Log out
      </button>
    </PageShell>
  );
}
