import assert from "node:assert/strict";
import { test } from "vitest";

import { ApiError, createApiClient } from "../src/api.js";

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json" },
  });
}

test("client sends credentials and manages CSRF across login and logout", async () => {
  const requests = [];
  const client = createApiClient({
    baseUrl: "http://api.example.test/",
    fetchImpl: async (url, options) => {
      requests.push({ url, options });
      if (url.endsWith("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "bootstrap-token" });
      }
      if (url.endsWith("/api/auth/login")) {
        return jsonResponse({
          id: 8,
          username: "test-user",
          role: "general",
          csrf_token: "authenticated-token",
        });
      }
      return new Response(null, { status: 204 });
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
  assert.ok(requests.every(({ options }) => options.credentials === "include"));
  assert.equal(
    requests[1].options.headers.get("X-CSRF-Token"),
    "bootstrap-token",
  );
  assert.equal(
    requests[2].options.headers.get("X-CSRF-Token"),
    "authenticated-token",
  );
  assert.deepEqual(JSON.parse(requests[1].options.body), {
    username: "test-user",
    password: "correct-password",
  });
});

test("client preserves authentication and authorization error statuses", async () => {
  const requests = [];
  const client = createApiClient({
    fetchImpl: async (url, options) => {
      requests.push({ url, options });
      if (url.endsWith("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "error-test-token" });
      }
      if (url.endsWith("/api/auth/login")) {
        return jsonResponse({ detail: "Invalid username or password" }, 401);
      }
      return jsonResponse({ detail: "Forbidden" }, 403);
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
    fetchImpl: async (url, options) => {
      requests.push({ url, options });
      if (url.endsWith("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "csrf-proof" });
      }
      if (url.endsWith("/api/entities")) {
        directoryAttempts += 1;
        if (directoryAttempts === 1) {
          return jsonResponse({ detail: "Authentication required" }, 401);
        }
        return jsonResponse({ individuals: [], companies: [] });
      }
      if (url.endsWith("/api/auth/refresh")) {
        return jsonResponse(
          { message: "Token refreshed" },
          200,
        );
      }
      throw new Error(`Unexpected request: ${url}`);
    },
  });

  const directory = await client.listEntities();

  assert.deepEqual(directory, { individuals: [], companies: [] });
  assert.deepEqual(
    requests.map(({ url, options }) => [url, options.method]),
    [
      ["http://api.example.test/api/entities", "GET"],
      ["http://api.example.test/api/auth/csrf", "GET"],
      ["http://api.example.test/api/auth/refresh", "POST"],
      ["http://api.example.test/api/entities", "GET"],
    ],
  );
  assert.equal(
    requests[2].options.headers.get("X-CSRF-Token"),
    "csrf-proof",
  );
  assert.ok(requests.every(({ options }) => options.credentials === "include"));
  assert.ok(
    requests.every(
      ({ options }) => !new Headers(options.headers).has("Authorization"),
    ),
  );
});

test("client surfaces refresh failures without retrying the original request", async () => {
  const requests = [];
  const client = createApiClient({
    fetchImpl: async (url, options) => {
      requests.push({ url, options });
      if (url.endsWith("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "csrf-proof" });
      }
      if (url.endsWith("/api/entities")) {
        return jsonResponse({ detail: "Authentication required" }, 401);
      }
      return jsonResponse({ detail: "Refresh token is invalid" }, 401);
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
    fetchImpl: async (url) => {
      if (url.endsWith("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "csrf-proof" });
      }
      return new Response(
        JSON.stringify({
          id: 8,
          username: "test-user",
          role: "general",
          csrf_token: "csrf-proof",
        }),
        {
          status: 200,
          headers: {
            "content-type": "application/json",
            "set-cookie": [
              `lektik_access=${accessToken}; HttpOnly`,
              `lektik_refresh=${refreshToken}; HttpOnly`,
            ].join(", "),
          },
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
    fetchImpl: async (url, options) => {
      requests.push({ url, options });
      if (url.endsWith("/api/auth/csrf")) {
        return jsonResponse({ csrf_token: "validation-token" });
      }
      return jsonResponse(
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
  assert.equal(
    requests[1].options.headers.get("X-CSRF-Token"),
    "validation-token",
  );
});
