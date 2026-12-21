import assert from "node:assert/strict";
import { AxiosError } from "axios";
import { test } from "vitest";

import { ApiError, createApiClient } from "../src/api.js";

function adapterResponse(config, data, status = 200, extraHeaders = {}) {
  const response = {
    data,
    status,
    statusText: String(status),
    headers: {
      ...(status === 204 ? {} : { "content-type": "application/json" }),
      ...extraHeaders,
    },
    config,
  };
  if (status >= 400) {
    return Promise.reject(
      new AxiosError(
        `Request failed with status code ${status}`,
        AxiosError.ERR_BAD_REQUEST,
        config,
        null,
        response,
      ),
    );
  }
  return Promise.resolve(response);
}

function fullUrl(config) {
  const base = (config.baseURL ?? "").replace(/\/+$/, "");
  const path = config.url ?? "";
  return `${base}${path}`;
}

test("client sends credentials and manages CSRF across login and logout", async () => {
  const requests = [];
  const client = createApiClient({
    baseUrl: "http://api.example.test/",
    adapter: async (config) => {
      const url = fullUrl(config);
      requests.push({
        url,
        method: config.method.toUpperCase(),
        withCredentials: config.withCredentials,
        headers: config.headers,
        data: config.data,
      });
      if (url.endsWith("/api/auth/csrf")) {
        return adapterResponse(config, { csrf_token: "bootstrap-token" });
      }
      if (url.endsWith("/api/auth/login")) {
        return adapterResponse(config, {
          id: 8,
          username: "test-user",
          role: "general",
          csrf_token: "authenticated-token",
        });
      }
      return adapterResponse(config, null, 204);
    },
  });

  const login = await client.login({
    username: "test-user",
    password: "correct-password",
  });
  assert.equal(login.role, "general");
  await client.logout();

  assert.deepEqual(
    requests.map(({ url }) => url),
    [
      "http://api.example.test/api/auth/csrf",
      "http://api.example.test/api/auth/login",
      "http://api.example.test/api/auth/logout",
    ],
  );
  assert.ok(requests.every(({ withCredentials }) => withCredentials === true));
  assert.equal(
    requests[1].headers.get("X-CSRF-Token"),
    "bootstrap-token",
  );
  assert.equal(
    requests[2].headers.get("X-CSRF-Token"),
    "authenticated-token",
  );
  assert.deepEqual(JSON.parse(requests[1].data), {
    username: "test-user",
    password: "correct-password",
  });
});

test("client preserves authentication and authorization error statuses", async () => {
  const requests = [];
  const client = createApiClient({
    adapter: async (config) => {
      const url = fullUrl(config);
      requests.push({ url, config });
      if (url.endsWith("/api/auth/csrf")) {
        return adapterResponse(config, { csrf_token: "error-test-token" });
      }
      if (url.endsWith("/api/auth/login")) {
        return adapterResponse(
          config,
          { detail: "Invalid username or password" },
          401,
        );
      }
      return adapterResponse(config, { detail: "Forbidden" }, 403);
    },
  });

  await assert.rejects(
    client.login({ username: "test-user", password: "wrong-password" }),
    (error) => {
      assert.ok(error instanceof ApiError);
      assert.equal(error.status, 401);
      assert.equal(error.message, "Invalid username or password");
      return true;
    },
  );
  await assert.rejects(client.listEntities(), (error) => {
    assert.ok(error instanceof ApiError);
    assert.equal(error.status, 403);
    assert.equal(error.message, "Forbidden");
    return true;
  });
  assert.equal(
    requests.some(({ url }) => url.endsWith("/api/auth/refresh")),
    false,
  );
});

test("client refreshes cookies and retries a protected request once", async () => {
  const requests = [];
  let directoryAttempts = 0;
  const client = createApiClient({
    baseUrl: "http://api.example.test",
    adapter: async (config) => {
      const url = fullUrl(config);
      requests.push({
        url,
        method: config.method.toUpperCase(),
        withCredentials: config.withCredentials,
        headers: config.headers,
      });
      if (url.endsWith("/api/auth/csrf")) {
        return adapterResponse(config, { csrf_token: "csrf-proof" });
      }
      if (url.endsWith("/api/entities")) {
        directoryAttempts += 1;
        if (directoryAttempts === 1) {
          return adapterResponse(
            config,
            { detail: "Authentication required" },
            401,
          );
        }
        return adapterResponse(config, { individuals: [], companies: [] });
      }
      if (url.endsWith("/api/auth/refresh")) {
        return adapterResponse(config, { message: "Token refreshed" }, 200);
      }
      throw new Error(`Unexpected request: ${url}`);
    },
  });

  const directory = await client.listEntities();

  assert.deepEqual(directory, { individuals: [], companies: [] });
  assert.deepEqual(
    requests.map(({ url, method }) => [url, method]),
    [
      ["http://api.example.test/api/entities", "GET"],
      ["http://api.example.test/api/auth/csrf", "GET"],
      ["http://api.example.test/api/auth/refresh", "POST"],
      ["http://api.example.test/api/entities", "GET"],
    ],
  );
  assert.equal(requests[2].headers.get("X-CSRF-Token"), "csrf-proof");
  assert.ok(requests.every(({ withCredentials }) => withCredentials === true));
  assert.ok(requests.every(({ headers }) => !headers.has("Authorization")));
});

test("client surfaces refresh failures without retrying the original request", async () => {
  const requests = [];
  const client = createApiClient({
    adapter: async (config) => {
      const url = fullUrl(config);
      requests.push({ url, config });
      if (url.endsWith("/api/auth/csrf")) {
        return adapterResponse(config, { csrf_token: "csrf-proof" });
      }
      if (url.endsWith("/api/entities")) {
        return adapterResponse(
          config,
          { detail: "Authentication required" },
          401,
        );
      }
      return adapterResponse(
        config,
        { detail: "Refresh token is invalid" },
        401,
      );
    },
  });

  await assert.rejects(client.listEntities(), (error) => {
    assert.ok(error instanceof ApiError);
    assert.equal(error.status, 401);
    assert.equal(error.message, "Refresh token is invalid");
    return true;
  });
  assert.equal(
    requests.filter(({ url }) => url.endsWith("/api/entities")).length,
    1,
  );
  assert.equal(
    requests.filter(({ url }) => url.endsWith("/api/auth/refresh")).length,
    1,
  );
});

test("client does not expose or store JWT cookie values", async () => {
  const accessToken = "server-issued-access-token";
  const refreshToken = "server-issued-refresh-token";
  const client = createApiClient({
    adapter: async (config) => {
      const url = fullUrl(config);
      if (url.endsWith("/api/auth/csrf")) {
        return adapterResponse(config, { csrf_token: "csrf-proof" });
      }
      return adapterResponse(
        config,
        {
          id: 8,
          username: "test-user",
          role: "general",
          csrf_token: "csrf-proof",
        },
        200,
        {
          "set-cookie": [
            `lektik_access=${accessToken}; HttpOnly`,
            `lektik_refresh=${refreshToken}; HttpOnly`,
          ].join(", "),
        },
      );
    },
  });

  const result = await client.login({
    username: "test-user",
    password: "correct-password",
  });

  assert.deepEqual(result, {
    id: 8,
    username: "test-user",
    role: "general",
    csrf_token: "csrf-proof",
  });
  assert.equal("access" in result, false);
  assert.equal("refresh" in result, false);
  assert.equal(JSON.stringify(result).includes(accessToken), false);
  assert.equal(JSON.stringify(result).includes(refreshToken), false);
});

test("client reports validation errors and sends the CSRF token", async () => {
  const requests = [];
  const client = createApiClient({
    adapter: async (config) => {
      const url = fullUrl(config);
      requests.push({ url, headers: config.headers });
      if (url.endsWith("/api/auth/csrf")) {
        return adapterResponse(config, { csrf_token: "validation-token" });
      }
      return adapterResponse(
        config,
        {
          detail: [
            {
              loc: ["body", "username"],
              msg: "Field required",
              type: "missing",
            },
          ],
        },
        422,
      );
    },
  });

  await assert.rejects(client.register({ password: "test-password" }), (error) => {
    assert.equal(error.status, 422);
    assert.equal(error.message, "body.username: Field required");
    return true;
  });
  assert.equal(requests[1].headers.get("X-CSRF-Token"), "validation-token");
});
