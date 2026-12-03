import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import bcrypt from "bcrypt";
import pg from "pg";

export async function seedAdmin(pool, username, password) {
  if (!pool || typeof pool.query !== "function") {
    throw new Error("A PostgreSQL pool is required");
  }
  if (typeof username !== "string" || !username.trim()) {
    throw new Error("ADMIN_USERNAME must be a non-empty string");
  }
  if (typeof password !== "string" || password.length === 0) {
    throw new Error("ADMIN_PASSWORD must be a non-empty string");
  }

  const hash = await bcrypt.hash(password, 10);
  const result = await pool.query(
    "INSERT INTO users (username_, password_, role) VALUES ($1, $2, 'admin') RETURNING id",
    [username, hash]
  );
  return result.rows[0].id;
}

async function main() {
  const { DATABASE_URL, ADMIN_USERNAME, ADMIN_PASSWORD } = process.env;
  if (!DATABASE_URL) {
    throw new Error("DATABASE_URL must be set");
  }
  if (!ADMIN_USERNAME || !ADMIN_PASSWORD) {
    throw new Error("ADMIN_USERNAME and ADMIN_PASSWORD must be set");
  }

  const pool = new pg.Pool({ connectionString: DATABASE_URL });
  try {
    const userId = await seedAdmin(pool, ADMIN_USERNAME, ADMIN_PASSWORD);
    console.log(`Created initial administrator account ${userId}.`);
  } finally {
    await pool.end();
  }
}

if (
  process.argv[1] &&
  pathToFileURL(resolve(process.argv[1])).href === import.meta.url
) {
  await main();
}
