import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError } from "./api.js";

function useCurrentUserQuery() {
  return useQuery({
    queryKey: ["auth", "me"],
    queryFn: () => api.getCurrentUser(),
  });
}

function useLogoutMutation() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.logout(),
    onSuccess: () => {
      navigate("/login", { replace: true });
      setTimeout(() => {
        queryClient.clear();
      }, 0);
    },
  });
}

function PageShell({ title, children }) {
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

export function LoginPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const loginMutation = useMutation({
    mutationFn: (credentials) => api.login(credentials),
    onSuccess: (user) => {
      queryClient.setQueryData(["auth", "me"], user);
      navigate("/dashboard", { replace: true });
    },
  });
  const error = loginMutation.error?.message ?? "";
  const submitting = loginMutation.isPending;

  function submit(event) {
    event.preventDefault();
    loginMutation.mutate({ username, password });
  }

  return (
    <PageShell title="Login">
      <p>Sign in to browse the entity directory.</p>
      {error && <p role="alert">{error}</p>}
      <form className="auth-form" onSubmit={submit}>
        <label htmlFor="login-username">Username</label>
        <input
          autoComplete="username"
          id="login-username"
          name="username"
          onChange={(event) => setUsername(event.target.value)}
          required
          value={username}
        />
        <label htmlFor="login-password">Password</label>
        <input
          autoComplete="current-password"
          id="login-password"
          name="password"
          onChange={(event) => setPassword(event.target.value)}
          required
          type="password"
          value={password}
        />
        <button className="app-button" disabled={submitting} type="submit">
          {submitting ? "Signing in..." : "Login"}
        </button>
      </form>
      <p>
        Need an account? <Link to="/register">Register</Link>
      </p>
    </PageShell>
  );
}

export function RegisterPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const registerMutation = useMutation({
    mutationFn: (credentials) => api.register(credentials),
  });
  const error = registerMutation.error?.message ?? "";
  const success = registerMutation.data
    ? `${registerMutation.data.message}. Please sign in.`
    : "";
  const submitting = registerMutation.isPending;

  function submit(event) {
    event.preventDefault();
    registerMutation.mutate({ username, password });
  }

  return (
    <PageShell title="Register">
      <p>Create an account to access the entity directory.</p>
      {error && <p role="alert">{error}</p>}
      {success && <p role="status">{success}</p>}
      <form className="auth-form" onSubmit={submit}>
        <label htmlFor="register-username">Username</label>
        <input
          autoComplete="username"
          id="register-username"
          name="username"
          onChange={(event) => setUsername(event.target.value)}
          required
          value={username}
        />
        <label htmlFor="register-password">Password</label>
        <input
          autoComplete="new-password"
          id="register-password"
          name="password"
          onChange={(event) => setPassword(event.target.value)}
          required
          type="password"
          value={password}
        />
        <button className="app-button" disabled={submitting} type="submit">
          {submitting ? "Creating account..." : "Register"}
        </button>
      </form>
      <p>
        Already registered? <Link to="/login">Login</Link>
      </p>
    </PageShell>
  );
}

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

export function IndividualProfilePage() {
  const { id } = useParams();
  const profileState = useProfileData(
    "individual",
    (entityId) => api.getIndividual(entityId),
    id,
  );
  const individual = profileState.profile?.individual;
  const related = profileState.profile?.related ?? {};
  const actions = profileState.profile?.regulatory_actions ?? [];
  const isAdmin = profileState.user?.role === "admin";

  return (
    <ProfileFrame
      error={profileState.error}
      loading={profileState.loading}
      onLogout={profileState.logout}
      title={individual?.display_name || "Individual profile"}
      type="Individual"
    >
      {individual && (
        <>
          <BasicInformation
            rows={[
              [
                "profile-basic-grid--one",
                [{ label: "Name", value: individual.display_name }],
              ],
              [
                "profile-basic-grid--three",
                [
                  { label: "NMLS ID", value: individual.nmls_id },
                  { label: "Phone", value: individual.phone },
                  { label: "Fax", value: individual.fax },
                ],
              ],
              [
                "profile-basic-grid--three",
                [
                  { label: "Other Names", value: individual.other_names },
                  {
                    label: "Prior Other Names",
                    value: individual.prior_other_names,
                  },
                  {
                    label: "Prior Legal Names",
                    value: individual.prior_legal_names,
                  },
                ],
              ],
              [
                "profile-basic-grid--one",
                [
                  {
                    label: "Regulatory Actions",
                    value:
                      actions.length > 0 ? "Yes" : "None posted in NMLS",
                    href: actions.length > 0 ? "#RegulatoryActions" : undefined,
                  },
                ],
              ],
            ]}
          />
          {isAdmin && (
            <RecordDisclosure
              excludedFields={new Set([
                "nmls_id",
                "first_name",
                "middle_name",
                "last_name",
                "display_name",
                "phone",
                "fax",
                "other_names",
                "prior_other_names",
                "prior_legal_names",
              ])}
              record={individual}
              title="Additional stored individual fields"
            />
          )}
          {isAdmin && (
            <RecordsSection
              records={related.names ?? []}
              title="Other Names"
            />
          )}
          {isAdmin && (
            <RecordsDisclosure
              records={related.employment_relationships ?? []}
              title="Employment History"
            />
          )}
          {isAdmin && (
            <LicenseSection licenses={related.licenses ?? []} />
          )}
          <RecordsSection
            id="RegulatoryActions"
            records={actions}
            title="Regulatory Actions"
          />
        </>
      )}
    </ProfileFrame>
  );
}

export function CompanyProfilePage() {
  const { id } = useParams();
  const profileState = useProfileData(
    "company",
    (entityId) => api.getCompany(entityId),
    id,
  );
  const company = profileState.profile?.company;
  const related = profileState.profile?.related ?? {};
  const isAdmin = profileState.user?.role === "admin";
  const companyNames = related.names ?? [];
  const licenses = related.licenses ?? [];
  const actions = related.regulatory_actions ?? [];
  const companyActionStatus =
    actions.length > 0 || company?.has_regulatory_actions === true
      ? "Yes"
      : company?.has_regulatory_actions === false
        ? "None posted in NMLS"
        : undefined;
  const namesByType = (nameType, primaryValue) => {
    const values = [
      primaryValue,
      ...companyNames
        .filter((record) => record.name_type === nameType)
        .map((record) => record.name),
    ]
      .filter(hasValue)
      .map((value) => String(value).trim());
    return [...new Set(values)].join("; ");
  };
  const branchUrl = isAdmin ? getBranchUrl(company?.branches_url) : null;

  return (
    <ProfileFrame
      error={profileState.error}
      loading={profileState.loading}
      onLogout={profileState.logout}
      title={company?.legal_name || "Company profile"}
      type="Company"
    >
      {company && (
        <>
          <BasicInformation
            rows={[
              [
                "profile-basic-grid--one",
                [{ label: "Name", value: company.legal_name }],
              ],
              [
                "profile-basic-grid--company-contact",
                [
                  { label: "NMLS ID", value: company.nmls_id },
                  { label: "Street Address", value: company.street_address },
                  { label: "Mailing Address", value: company.mailing_address },
                  { label: "Phone", value: company.phone },
                  { label: "Toll-Free Number", value: company.toll_free_number },
                  { label: "Fax", value: company.fax },
                  { label: "Website", value: company.website },
                  { label: "Email", value: company.email },
                ],
              ],
              ...(isAdmin
                ? [
                    [
                      "profile-basic-grid--four",
                      [
                        {
                          label: "Other Trade Names",
                          value: namesByType("OTHER_TRADE", company.trade_name),
                        },
                        {
                          label: "Prior Other Trade Names",
                          value: namesByType("PRIOR_OTHER_TRADE"),
                        },
                        {
                          label: "Prior Legal Names",
                          value: namesByType("PRIOR_LEGAL"),
                        },
                        {
                          label: "Sponsored MLOs",
                          value: formatCount(company.sponsored_mlos),
                        },
                      ],
                    ],
                    [
                      "profile-basic-grid--five",
                      [
                        { label: "Fiscal Year End", value: company.fiscal_year_end },
                        { label: "Formed In", value: company.formed_in },
                        {
                          label: "Date Formed",
                          value: formatDate(company.date_formed),
                        },
                        { label: "Stock Symbol", value: company.stock_symbol },
                        {
                          label: "Business Structure",
                          value: company.business_structure,
                        },
                      ],
                    ],
                    [
                      "profile-basic-grid--one",
                      [
                        {
                          label: "Regulatory Actions",
                          value: companyActionStatus,
                          href: actions.length ? "#RegulatoryActions" : undefined,
                        },
                      ],
                    ],
                  ]
                : []),
            ]}
          />
          {isAdmin && (
            <RecordDisclosure
              excludedFields={new Set([
                "nmls_id",
                "legal_name",
                "display_name",
                "street_address",
                "mailing_address",
                "phone",
                "toll_free_number",
                "fax",
                "website",
                "email",
                "trade_name",
                "sponsored_mlos",
                "fiscal_year_end",
                "formed_in",
                "date_formed",
                "stock_symbol",
                "business_structure",
                "has_regulatory_actions",
                "active_branch_count",
                "inactive_branch_count",
                "branches_url",
              ])}
              record={company}
              title="Additional stored company fields"
            />
          )}
          {isAdmin &&
            (hasValue(company.active_branch_count) ||
              hasValue(company.inactive_branch_count) ||
              branchUrl) && (
              <details className="profile-card profile-disclosure">
                <summary>Branch Summary</summary>
                <DataFields
                  className="profile-fields"
                  fields={[
                    {
                      label: "Active Branch Count",
                      value: formatCount(company.active_branch_count),
                    },
                    {
                      label: "Inactive Branch Count",
                      value: formatCount(company.inactive_branch_count),
                    },
                    {
                      label: "Branches Page",
                      value: branchUrl
                        ? "Open branch information on NMLS Consumer Access"
                        : undefined,
                      href: branchUrl ?? undefined,
                      target: branchUrl ? "_blank" : undefined,
                      rel: branchUrl ? "noopener noreferrer" : undefined,
                    },
                  ]}
                />
              </details>
            )}
          {isAdmin && <LicenseSection licenses={licenses} />}
          {isAdmin && (
            <RecordsSection
              id="RegulatoryActions"
              records={actions}
              title="Regulatory Actions"
            />
          )}
          {isAdmin && (
            <RecordsDisclosure
              records={related.employment_relationships ?? []}
              title="Employment Relationships"
            />
          )}
          {isAdmin && (
            <RecordsSection
              records={related.license_trade_names ?? []}
              title="License Trade Names"
            />
          )}
          {isAdmin && (
            <RecordsSection
              records={related.license_status_history ?? []}
              title="License Status History"
            />
          )}
        </>
      )}
    </ProfileFrame>
  );
}

function useProfileData(entityType, loadProfile, id) {
  const navigate = useNavigate();
  const userQuery = useCurrentUserQuery();
  const profileQuery = useQuery({
    queryKey: [entityType, id],
    queryFn: () => loadProfile(id),
    enabled: Boolean(userQuery.data),
  });
  const logoutMutation = useLogoutMutation();

  useEffect(() => {
    if (
      (userQuery.error instanceof ApiError &&
        userQuery.error.status === 401) ||
      (profileQuery.error instanceof ApiError &&
        profileQuery.error.status === 401)
    ) {
      navigate("/login", { replace: true });
    }
  }, [navigate, profileQuery.error, userQuery.error]);

  const activeError =
    userQuery.error ?? profileQuery.error ?? logoutMutation.error;
  const isUnauthorized =
    activeError instanceof ApiError && activeError.status === 401;

  return {
    loading:
      userQuery.isLoading ||
      (Boolean(userQuery.data) && profileQuery.isLoading),
    user: userQuery.data ?? null,
    profile: profileQuery.data ?? null,
    error: isUnauthorized ? "" : (activeError?.message ?? ""),
    logout: () => logoutMutation.mutate(),
  };
}

function ProfileFrame({ error, loading, onLogout, title, type, children }) {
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

function BasicInformation({ rows }) {
  const visibleRows = rows
    .map(([className, fields]) => [
      className,
      fields.filter((field) => hasValue(field.value)),
    ])
    .filter(([, fields]) => fields.length > 0);

  if (visibleRows.length === 0) {
    return null;
  }
  return (
    <section className="profile-card">
      <h2>Basic Information</h2>
      <div className="profile-basic-info">
        {visibleRows.map(([className, fields], rowIndex) => (
          <div
            className={`profile-basic-grid ${className}`}
            key={`${className}-${rowIndex}`}
          >
            {fields.map((field) => (
              <dl className="profile-basic-field" key={field.label}>
                <dt>{field.label}:</dt>
                <dd>
                  {field.href ? (
                    <a href={field.href}>{field.value}</a>
                  ) : (
                    field.value
                  )}
                </dd>
              </dl>
            ))}
          </div>
        ))}
      </div>
    </section>
  );
}

function DataFields({ className, fields }) {
  const visibleFields = fields.filter((field) => hasValue(field.value));
  if (visibleFields.length === 0) {
    return null;
  }
  return (
    <dl className={className}>
      {visibleFields.map((field) => (
        <FragmentField field={field} key={field.label} />
      ))}
    </dl>
  );
}

function FragmentField({ field }) {
  return (
    <>
      <dt>{field.label}</dt>
      <dd>
        {field.href ? (
          <a
            href={field.href}
            rel={field.rel}
            target={field.target}
          >
            {field.value}
          </a>
        ) : (
          field.value
        )}
      </dd>
    </>
  );
}

function RecordDisclosure({ excludedFields, record, title }) {
  const fields = Object.entries(record)
    .filter(([name, value]) => !excludedFields.has(name) && hasValue(value))
    .map(([name, value]) => ({ label: humanize(name), value }));
  if (fields.length === 0) {
    return null;
  }
  return (
    <details className="profile-card profile-disclosure">
      <summary>{title}</summary>
      <DataFields className="profile-fields" fields={fields} />
    </details>
  );
}

function RecordsSection({ id, records, title }) {
  const visibleRecords = records.filter((record) =>
    Object.values(record).some(hasValue),
  );
  if (visibleRecords.length === 0) {
    return null;
  }
  return (
    <section className="profile-card" id={id}>
      <h2>{title}</h2>
      <RecordList records={visibleRecords} />
    </section>
  );
}

function RecordsDisclosure({ records, title }) {
  const visibleRecords = records.filter((record) =>
    Object.values(record).some(hasValue),
  );
  if (visibleRecords.length === 0) {
    return null;
  }
  return (
    <details className="profile-card profile-disclosure">
      <summary>{title}</summary>
      <RecordList records={visibleRecords} />
    </details>
  );
}

function RecordList({ records }) {
  return (
    <div className="profile-record-list">
      {records.map((record, index) => (
        <article className="profile-record" key={record.id ?? index}>
          <DataFields
            className="profile-fields"
            fields={Object.entries(record)
              .filter(([, value]) => hasValue(value))
              .map(([name, value]) => ({
                label: humanize(name),
                value: formatValue(value),
              }))}
          />
        </article>
      ))}
    </div>
  );
}

function LicenseSection({ licenses }) {
  const visibleLicenses = licenses.slice(0, 5);
  const additionalLicenses = licenses.slice(5);
  if (visibleLicenses.length === 0) {
    return null;
  }
  return (
    <section className="profile-card">
      <h2>State Licenses and Registrations</h2>
      <RecordList records={visibleLicenses} />
      {additionalLicenses.length > 0 && (
        <details className="profile-disclosure license-expansion">
          <summary>
            View all licenses ({additionalLicenses.length} more)
          </summary>
          <RecordList records={additionalLicenses} />
        </details>
      )}
    </section>
  );
}

function hasValue(value) {
  return (
    value !== null &&
    value !== undefined &&
    (typeof value !== "string" || value.trim() !== "")
  );
}

function humanize(value) {
  return value.replaceAll("_", " ");
}

function formatValue(value) {
  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }
  return value;
}

function formatCount(value) {
  return typeof value === "number"
    ? new Intl.NumberFormat("en-US").format(value)
    : value;
}

function formatDate(value) {
  if (typeof value !== "string") {
    return value;
  }
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
  return match ? `${match[2]}/${match[3]}/${match[1]}` : value;
}

function getBranchUrl(value) {
  if (typeof value !== "string" || !value.trim()) {
    return null;
  }
  const branchPath = value.trim();
  const nmlsOrigin = "https://www.nmlsconsumeraccess.org";
  if (branchPath.startsWith("/") && !branchPath.startsWith("//")) {
    return `${nmlsOrigin}${branchPath}`;
  }
  try {
    const url = new URL(branchPath);
    return url.origin === nmlsOrigin && url.pathname.startsWith("/")
      ? url.href
      : null;
  } catch {
    return null;
  }
}

export function NotFoundPage() {
  return (
    <PageShell title="Page not found">
      <Link to="/login">Return to login</Link>
    </PageShell>
  );
}
