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
  const responses = [
    jsonResponse({ detail: "Authentication required" }, 401),
    jsonResponse({ detail: "Forbidden" }, 403),
  ];
  const client = createApiClient({
    fetchImpl: async () => responses.shift(),
  });

  await assert.rejects(client.getCurrentUser(), (error) => {
    assert.ok(error instanceof ApiError);
    assert.equal(error.status, 401);
    assert.equal(error.message, "Authentication required");
    return true;
  });
  await assert.rejects(client.listEntities(), (error) => {
    assert.equal(error.status, 403);
    assert.equal(error.message, "Forbidden");
    return true;
  });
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
