const DEFAULT_API_BASE_URL =
  import.meta.env?.VITE_API_BASE_URL ?? "http://localhost:8000";
const STATE_CHANGING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);
const AUTH_PATHS_WITHOUT_REFRESH = new Set([
  "/api/auth/csrf",
  "/api/auth/register",
  "/api/auth/login",
  "/api/auth/refresh",
  "/api/auth/logout",
]);

function formatDetail(detail) {
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        const location = Array.isArray(item.loc) ? item.loc.join(".") : "";
        return location ? `${location}: ${item.msg}` : item.msg;
      })
      .join("; ");
  }
  if (detail && typeof detail === "object") {
    return JSON.stringify(detail);
  }
  return "The request failed.";
}

export class ApiError extends Error {
  constructor(status, detail) {
    super(formatDetail(detail));
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function readResponse(response) {
  if (response.status === 204) {
    return undefined;
  }

  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) {
    throw new ApiError(response.status, "The API returned an invalid response.");
  }

  const data = await response.json();
  if (!response.ok) {
    throw new ApiError(response.status, data.detail ?? data);
  }
  return data;
}

export function createApiClient({
  baseUrl = DEFAULT_API_BASE_URL,
  fetchImpl = globalThis.fetch,
} = {}) {
  const apiBaseUrl = baseUrl.replace(/\/+$/, "");
  let csrfToken = null;
  let csrfRequest = null;
  let refreshRequest = null;

  async function bootstrapCsrfToken() {
    if (csrfToken) {
      return csrfToken;
    }
    if (!csrfRequest) {
      csrfRequest = fetchImpl(`${apiBaseUrl}/api/auth/csrf`, {
        method: "GET",
        credentials: "include",
        headers: { Accept: "application/json" },
      })
        .then(readResponse)
        .then((data) => {
          if (typeof data?.csrf_token !== "string") {
            throw new ApiError(
              502,
              "The API did not provide a CSRF token.",
            );
          }
          csrfToken = data.csrf_token;
          return csrfToken;
        })
        .finally(() => {
          csrfRequest = null;
        });
    }
    return csrfRequest;
  }

  async function request(path, options = {}, retryAfterRefresh = true) {
    const method = (options.method ?? "GET").toUpperCase();
    const headers = new Headers(options.headers);
    headers.set("Accept", "application/json");

    let body = options.body;
    if (body !== undefined && typeof body !== "string") {
      headers.set("Content-Type", "application/json");
      body = JSON.stringify(body);
    }

    if (STATE_CHANGING_METHODS.has(method)) {
      headers.set("X-CSRF-Token", await bootstrapCsrfToken());
    }

    const response = await fetchImpl(`${apiBaseUrl}${path}`, {
      ...options,
      method,
      headers,
      body,
      credentials: "include",
    });

    if (
      response.status === 401 &&
      retryAfterRefresh &&
      !AUTH_PATHS_WITHOUT_REFRESH.has(path)
    ) {
      await refreshSession();
      return request(path, options, false);
    }

    const data = await readResponse(response);

    if (path === "/api/auth/login") {
      if (typeof data?.csrf_token !== "string") {
        throw new ApiError(502, "The API did not provide a CSRF token.");
      }
      csrfToken = data.csrf_token;
    } else if (path === "/api/auth/logout") {
      csrfToken = null;
    }

    return data;
  }

  function refreshSession() {
    if (!refreshRequest) {
      refreshRequest = request(
        "/api/auth/refresh",
        { method: "POST" },
        false,
      )
        .catch((error) => {
          csrfToken = null;
          throw error;
        })
        .finally(() => {
          refreshRequest = null;
        });
    }
    return refreshRequest;
  }

  return {
    request,
    login: (credentials) =>
      request("/api/auth/login", { method: "POST", body: credentials }),
    register: (credentials) =>
      request("/api/auth/register", { method: "POST", body: credentials }),
    refresh: refreshSession,
    logout: () => request("/api/auth/logout", { method: "POST" }),
    getCurrentUser: () => request("/api/auth/me"),
    listEntities: () => request("/api/entities"),
    getIndividual: (id) => request(`/api/individuals/${id}`),
    getCompany: (id) => request(`/api/companies/${id}`),
  };
}

export const api = createApiClient();
