import axios from "axios";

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

function getHeader(headers, name) {
  if (!headers) {
    return undefined;
  }
  if (typeof headers.get === "function") {
    return headers.get(name);
  }
  const lowerName = name.toLowerCase();
  return headers[name] ?? headers[lowerName];
}

function getPath(url = "") {
  if (/^https?:\/\//i.test(url)) {
    return new URL(url).pathname;
  }
  return url.startsWith("/") ? url : `/${url}`;
}

export function createApiClient({
  baseUrl = DEFAULT_API_BASE_URL,
  adapter,
} = {}) {
  const apiBaseUrl = baseUrl.replace(/\/+$/, "");
  let csrfToken = null;
  let csrfRequest = null;
  let refreshRequest = null;

  const client = axios.create({
    baseURL: apiBaseUrl,
    withCredentials: true,
    headers: { Accept: "application/json" },
    ...(adapter ? { adapter } : {}),
  });

  async function bootstrapCsrfToken() {
    if (csrfToken) {
      return csrfToken;
    }
    if (!csrfRequest) {
      csrfRequest = client
        .get("/api/auth/csrf")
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

  function refreshSession() {
    if (!refreshRequest) {
      refreshRequest = client
        .post("/api/auth/refresh")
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

  client.interceptors.request.use(async (config) => {
    const method = (config.method ?? "GET").toUpperCase();
    const path = getPath(config.url);
    if (STATE_CHANGING_METHODS.has(method) && path !== "/api/auth/csrf") {
      const token = await bootstrapCsrfToken();
      config.headers.set("X-CSRF-Token", token);
    }
    return config;
  });

  client.interceptors.response.use(
    (response) => {
      if (response.status === 204) {
        return undefined;
      }

      const contentType = getHeader(response.headers, "content-type") ?? "";
      if (!contentType.includes("application/json")) {
        throw new ApiError(
          response.status,
          "The API returned an invalid response.",
        );
      }

      const data = response.data;
      const path = getPath(response.config?.url);

      if (path === "/api/auth/login") {
        if (typeof data?.csrf_token !== "string") {
          throw new ApiError(502, "The API did not provide a CSRF token.");
        }
        csrfToken = data.csrf_token;
      } else if (path === "/api/auth/logout") {
        csrfToken = null;
      }

      return data;
    },
    async (error) => {
      if (error instanceof ApiError) {
        throw error;
      }

      const response = error?.response;
      const config = error?.config;
      const path = getPath(config?.url);

      if (
        response?.status === 401 &&
        config &&
        !config._retry &&
        !AUTH_PATHS_WITHOUT_REFRESH.has(path)
      ) {
        config._retry = true;
        await refreshSession();
        return client.request(config);
      }

      if (!response) {
        throw new ApiError(0, error?.message || "The request failed.");
      }

      const contentType = getHeader(response.headers, "content-type") ?? "";
      if (!contentType.includes("application/json")) {
        throw new ApiError(
          response.status,
          "The API returned an invalid response.",
        );
      }

      const data = response.data;
      throw new ApiError(response.status, data?.detail ?? data);
    },
  );

  function request(path, options = {}) {
    const { body, method = "GET", headers, ...rest } = options;
    return client.request({
      ...rest,
      url: path,
      method,
      headers,
      data: body,
    });
  }

  return {
    request,
    login: (credentials) => client.post("/api/auth/login", credentials),
    register: (credentials) => client.post("/api/auth/register", credentials),
    refresh: refreshSession,
    logout: () => client.post("/api/auth/logout"),
    getCurrentUser: () => client.get("/api/auth/me"),
    listEntities: () => client.get("/api/entities"),
    getIndividual: (id) => client.get(`/api/individuals/${id}`),
    getCompany: (id) => client.get(`/api/companies/${id}`),
  };
}

export const api = createApiClient();
