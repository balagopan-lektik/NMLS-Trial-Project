import assert from "node:assert/strict";
import { once } from "node:events";
import express from "express";
import pg from "pg";
import { after, before, test } from "node:test";
import { createSessionMiddleware } from "../app.js";

const databaseUrl = process.env.DATABASE_URL;
const sessionSecret = process.env.SESSION_SECRET;

if (!databaseUrl) {
  throw new Error("DATABASE_URL must be set in .env.test");
}
if (typeof sessionSecret !== "string" || Buffer.byteLength(sessionSecret) < 32) {
  throw new Error("SESSION_SECRET must contain at least 32 bytes in .env.test");
}

const pool = new pg.Pool({ connectionString: databaseUrl });
const app = express();
app.use(createSessionMiddleware({ pool, sessionSecret }));
app.get("/counter", (req, res) => {
  req.session.counter = (req.session.counter || 0) + 1;
  res.json({ counter: req.session.counter });
});

let server;
let baseUrl;

before(async () => {
  await pool.query("SELECT 1");
  server = app.listen(0, "127.0.0.1");
  await once(server, "listening");
  const address = server.address();
  assert.ok(address && typeof address !== "string");
  baseUrl = `http://127.0.0.1:${address.port}`;
});

after(async () => {
  if (server) {
    await new Promise((resolve, reject) => {
      server.close((error) => (error ? reject(error) : resolve()));
    });
  }
  await pool.end();
});

test("session data persists across HTTP requests", async () => {
  const firstResponse = await fetch(`${baseUrl}/counter`);
  assert.equal(firstResponse.status, 200);
  assert.deepEqual(await firstResponse.json(), { counter: 1 });

  const cookie = firstResponse.headers.get("set-cookie")?.split(";", 1)[0];
  assert.ok(cookie, "the first response should set a session cookie");

  const secondResponse = await fetch(`${baseUrl}/counter`, {
    headers: { cookie },
  });
  assert.equal(secondResponse.status, 200);
  assert.deepEqual(await secondResponse.json(), { counter: 2 });
});
