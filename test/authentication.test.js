import assert from "node:assert/strict";
import { once } from "node:events";
import { randomUUID } from "node:crypto";
import express from "express";
import bcrypt from "bcrypt";
import pg from "pg";
import { after, afterEach, before, test } from "node:test";
import {
  createApp,
  createSessionMiddleware,
  requireRoles,
} from "../app.js";
import { seedAdmin } from "../scripts/seed-admin.js";

const databaseUrl = process.env.DATABASE_URL;
const sessionSecret = process.env.SESSION_SECRET;

if (!databaseUrl) {
  throw new Error("DATABASE_URL must be set in .env.test");
}
if (typeof sessionSecret !== "string" || Buffer.byteLength(sessionSecret) < 32) {
  throw new Error("SESSION_SECRET must contain at least 32 bytes in .env.test");
}

const pool = new pg.Pool({ connectionString: databaseUrl });
const app = createApp({ pool, sessionSecret });
let roleOverride = null;
const rolePool = {
  query(query, values) {
    if (roleOverride !== null && query === "SELECT role FROM users WHERE id = $1") {
      return Promise.resolve({ rows: [{ role: roleOverride }] });
    }
    return pool.query(query, values);
  },
};
const seedApp = express();
seedApp.use(createSessionMiddleware({ pool, sessionSecret }));
seedApp.get("/seed-session", (req, res) => {
  req.session.preAuth = true;
  res.sendStatus(200);
});
const roleApp = express();
roleApp.use(createSessionMiddleware({ pool, sessionSecret }));
roleApp.get(
  "/admin-only",
  requireRoles(rolePool, ["admin"]),
  (req, res) => res.json(req.authenticatedUser)
);
roleApp.get(
  "/unconfigured",
  requireRoles(rolePool),
  (_req, res) => res.sendStatus(200)
);

const sessionIds = new Set();
const registeredUsernames = new Set();
const password = "test-password-for-login";
const username = `login_test_${randomUUID().replaceAll("-", "")}`;
const roleUsername = `role_test_${randomUUID().replaceAll("-", "")}`;
let userId;
let roleUserId;
let appServer;
let seedServer;
let roleServer;
let appUrl;
let seedUrl;
let roleUrl;

function listen(application) {
  const server = application.listen(0, "127.0.0.1");
  return once(server, "listening").then(() => server);
}

function getSessionId(cookie) {
  const value = decodeURIComponent(cookie.split("=", 2)[1]);
  assert.ok(value.startsWith("s:"), "expected a signed session cookie");
  return value.slice(2).split(".", 1)[0];
}

async function seedSession() {
  const response = await fetch(`${seedUrl}/seed-session`);
  assert.equal(response.status, 200);
  const cookie = response.headers.get("set-cookie")?.split(";", 1)[0];
  assert.ok(cookie, "the seed response should set a session cookie");
  sessionIds.add(getSessionId(cookie));
  return cookie;
}

async function closeServer(server) {
  if (!server) return;
  await new Promise((resolve, reject) => {
    server.close((error) => (error ? reject(error) : resolve()));
  });
}

before(async () => {
  await pool.query("SELECT 1");
  const hash = await bcrypt.hash(password, 10);
  const result = await pool.query(
    "INSERT INTO users (username_, password_, role) VALUES ($1, $2, $3) RETURNING id",
    [username, hash, "general"]
  );
  userId = result.rows[0].id;
  const roleHash = await bcrypt.hash(password, 10);
  const roleUserResult = await pool.query(
    "INSERT INTO users (username_, password_, role) VALUES ($1, $2, $3) RETURNING id",
    [roleUsername, roleHash, "general"]
  );
  roleUserId = roleUserResult.rows[0].id;

  appServer = await listen(app);
  seedServer = await listen(seedApp);
  roleServer = await listen(roleApp);
  appUrl = `http://127.0.0.1:${appServer.address().port}`;
  seedUrl = `http://127.0.0.1:${seedServer.address().port}`;
  roleUrl = `http://127.0.0.1:${roleServer.address().port}`;
});

afterEach(async () => {
  roleOverride = null;

  if (roleUserId !== undefined) {
    await pool.query("UPDATE users SET role = 'general' WHERE id = $1", [
      roleUserId,
    ]);
  }

  if (registeredUsernames.size > 0) {
    await pool.query("DELETE FROM users WHERE username_ = ANY($1)", [
      [...registeredUsernames],
    ]);
    registeredUsernames.clear();
  }

  if (sessionIds.size > 0) {
    await pool.query("DELETE FROM user_sessions WHERE sid = ANY($1)", [
      [...sessionIds],
    ]);
    sessionIds.clear();
  }
});

after(async () => {
  await closeServer(appServer);
  await closeServer(seedServer);
  await closeServer(roleServer);
  if (userId !== undefined) {
    await pool.query("DELETE FROM users WHERE id = ANY($1)", [
      [userId, roleUserId].filter((id) => id !== undefined),
    ]);
  }
  await pool.end();
});

test("valid credentials establish a regenerated persistent session", async () => {
  const previousCookie = await seedSession();
  const previousSessionId = getSessionId(previousCookie);

  const response = await fetch(`${appUrl}/login`, {
    method: "POST",
    headers: {
      "content-type": "application/x-www-form-urlencoded",
      cookie: previousCookie,
    },
    body: new URLSearchParams({ username, password }),
    redirect: "manual",
  });

  assert.equal(response.status, 302);
  assert.equal(response.headers.get("location"), "/dashboard");
  const newCookie = response.headers.get("set-cookie")?.split(";", 1)[0];
  assert.ok(newCookie, "successful login should set an authenticated cookie");
  const newSessionId = getSessionId(newCookie);
  sessionIds.add(newSessionId);
  assert.notEqual(newSessionId, previousSessionId);

  const dashboardResponse = await fetch(`${appUrl}/dashboard`, {
    headers: { cookie: newCookie },
    redirect: "manual",
  });
  assert.equal(dashboardResponse.status, 200);
  assert.match(await dashboardResponse.text(), /You are logged in with general!/);

  const storedSessions = await pool.query(
    "SELECT sid, sess FROM user_sessions WHERE sid = ANY($1)",
    [[previousSessionId, newSessionId]]
  );
  assert.equal(storedSessions.rows.length, 1);
  assert.equal(storedSessions.rows[0].sid, newSessionId);
  assert.equal(storedSessions.rows[0].sess.userId, userId);
  assert.equal(storedSessions.rows[0].sess.preAuth, undefined);
});

test("unauthenticated dashboard requests redirect to login", async () => {
  const response = await fetch(`${appUrl}/dashboard`, { redirect: "manual" });

  assert.equal(response.status, 302);
  assert.equal(response.headers.get("location"), "/");
});

test("logout invalidates the session and prevents later dashboard access", async () => {
  const previousCookie = await seedSession();
  const loginResponse = await fetch(`${appUrl}/login`, {
    method: "POST",
    headers: {
      "content-type": "application/x-www-form-urlencoded",
      cookie: previousCookie,
    },
    body: new URLSearchParams({ username, password }),
    redirect: "manual",
  });
  assert.equal(loginResponse.status, 302);
  const authenticatedCookie = loginResponse.headers
    .get("set-cookie")
    ?.split(";", 1)[0];
  assert.ok(authenticatedCookie);
  const authenticatedSessionId = getSessionId(authenticatedCookie);
  sessionIds.add(authenticatedSessionId);

  const logoutResponse = await fetch(`${appUrl}/logout`, {
    method: "POST",
    headers: { cookie: authenticatedCookie },
    redirect: "manual",
  });
  assert.equal(logoutResponse.status, 302);
  assert.equal(logoutResponse.headers.get("location"), "/");

  const storedSession = await pool.query(
    "SELECT sid FROM user_sessions WHERE sid = $1",
    [authenticatedSessionId]
  );
  assert.equal(storedSession.rows.length, 0);

  const dashboardResponse = await fetch(`${appUrl}/dashboard`, {
    headers: { cookie: authenticatedCookie },
    redirect: "manual",
  });
  assert.equal(dashboardResponse.status, 302);
  assert.equal(dashboardResponse.headers.get("location"), "/");
});

test("unknown usernames receive the generic login failure", async () => {
  const response = await fetch(`${appUrl}/login`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username: `${username}_unknown`, password }),
    redirect: "manual",
  });

  assert.equal(response.status, 401);
  assert.match(await response.text(), /Invalid username or password/);
});

test("incorrect passwords receive the same generic login failure", async () => {
  const response = await fetch(`${appUrl}/login`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username, password: "incorrect-password" }),
    redirect: "manual",
  });

  assert.equal(response.status, 401);
  assert.match(await response.text(), /Invalid username or password/);
});

test("public registration ignores submitted roles and assigns general", async () => {
  const formResponse = await fetch(`${appUrl}/register`);
  assert.equal(formResponse.status, 200);
  assert.doesNotMatch(await formResponse.text(), /name="role"/);

  for (const submittedRole of ["admin", "individual", "company"]) {
    const newUsername = `forged_${submittedRole}_${randomUUID().replaceAll("-", "")}`;
    registeredUsernames.add(newUsername);

    const response = await fetch(`${appUrl}/register`, {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        username: newUsername,
        password: "test-registration-password",
        role: submittedRole,
      }),
      redirect: "manual",
    });

    assert.equal(response.status, 302);
    assert.equal(response.headers.get("location"), "/");
    const result = await pool.query(
      "SELECT role, password_ FROM users WHERE username_ = $1",
      [newUsername]
    );
    assert.equal(result.rows.length, 1);
    assert.equal(result.rows[0].role, "general");
    assert.equal(
      await bcrypt.compare("test-registration-password", result.rows[0].password_),
      true
    );
  }
});

test("duplicate usernames show a registration error without changing the account", async () => {
  const response = await fetch(`${appUrl}/register`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      username,
      password: "different-password",
    }),
    redirect: "manual",
  });

  assert.equal(response.status, 409);
  assert.match(
    await response.text(),
    /Username already exists\. Please choose another one\./
  );
  const result = await pool.query(
    "SELECT password_ FROM users WHERE username_ = $1",
    [username]
  );
  assert.equal(result.rows.length, 1);
  assert.equal(await bcrypt.compare(password, result.rows[0].password_), true);
});

test("database rejects unrecognized account roles", async () => {
  await assert.rejects(
    pool.query(
      "INSERT INTO users (username_, password_, role) VALUES ($1, $2, $3)",
      [`invalid_role_${randomUUID()}`, "not-a-real-password-hash", "unknown"]
    ),
    (error) => error.code === "23514"
  );
});

test("role middleware allows an explicitly permitted current role", async () => {
  await pool.query("UPDATE users SET role = 'admin' WHERE id = $1", [roleUserId]);
  const loginResponse = await fetch(`${appUrl}/login`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username: roleUsername, password }),
    redirect: "manual",
  });
  const cookie = loginResponse.headers.get("set-cookie")?.split(";", 1)[0];
  assert.ok(cookie);
  sessionIds.add(getSessionId(cookie));

  const response = await fetch(`${roleUrl}/admin-only`, {
    headers: { cookie },
  });
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { id: roleUserId, role: "admin" });
});

test("role middleware denies a role outside the explicit allowlist", async () => {
  const loginResponse = await fetch(`${appUrl}/login`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username: roleUsername, password }),
    redirect: "manual",
  });
  const cookie = loginResponse.headers.get("set-cookie")?.split(";", 1)[0];
  assert.ok(cookie);
  sessionIds.add(getSessionId(cookie));

  const response = await fetch(`${roleUrl}/admin-only`, {
    headers: { cookie },
  });
  assert.equal(response.status, 403);
});

test("role revocation takes effect on the next protected request", async () => {
  await pool.query("UPDATE users SET role = 'admin' WHERE id = $1", [roleUserId]);
  const loginResponse = await fetch(`${appUrl}/login`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username: roleUsername, password }),
    redirect: "manual",
  });
  const cookie = loginResponse.headers.get("set-cookie")?.split(";", 1)[0];
  assert.ok(cookie);
  sessionIds.add(getSessionId(cookie));

  const allowedResponse = await fetch(`${roleUrl}/admin-only`, {
    headers: { cookie },
  });
  assert.equal(allowedResponse.status, 200);

  await pool.query("UPDATE users SET role = 'general' WHERE id = $1", [roleUserId]);
  const revokedResponse = await fetch(`${roleUrl}/admin-only`, {
    headers: { cookie },
  });
  assert.equal(revokedResponse.status, 403);
});

test("unknown roles and unconfigured permissions are denied", async () => {
  const loginResponse = await fetch(`${appUrl}/login`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username: roleUsername, password }),
    redirect: "manual",
  });
  const cookie = loginResponse.headers.get("set-cookie")?.split(";", 1)[0];
  assert.ok(cookie);
  sessionIds.add(getSessionId(cookie));

  roleOverride = "unrecognized";
  const unknownRoleResponse = await fetch(`${roleUrl}/admin-only`, {
    headers: { cookie },
  });
  assert.equal(unknownRoleResponse.status, 403);

  const unconfiguredResponse = await fetch(`${roleUrl}/unconfigured`, {
    headers: { cookie },
  });
  assert.equal(unconfiguredResponse.status, 403);
});

test("admin seeding stores a bcrypt hash instead of the supplied password", async () => {
  const adminUsername = `seed_admin_${randomUUID().replaceAll("-", "")}`;
  const adminPassword = randomUUID() + randomUUID();
  registeredUsernames.add(adminUsername);

  const adminId = await seedAdmin(pool, adminUsername, adminPassword);
  const result = await pool.query(
    "SELECT id, role, password_ FROM users WHERE username_ = $1",
    [adminUsername]
  );

  assert.equal(result.rows.length, 1);
  assert.equal(result.rows[0].id, adminId);
  assert.equal(result.rows[0].role, "admin");
  assert.notEqual(result.rows[0].password_, adminPassword);
  assert.equal(await bcrypt.compare(adminPassword, result.rows[0].password_), true);
});
