import pg from "pg";
import { createApp } from "./app.js";

const databaseUrl = process.env.DATABASE_URL;
const sessionSecret = process.env.SESSION_SECRET;

if (!databaseUrl) {
  throw new Error("DATABASE_URL must be set");
}
if (typeof sessionSecret !== "string" || Buffer.byteLength(sessionSecret) < 32) {
  throw new Error("SESSION_SECRET must contain at least 32 bytes");
}

const pool = new pg.Pool({ connectionString: databaseUrl });
pool.on("error", (error) => {
  console.error("Unexpected PostgreSQL pool error", error);
});

await pool.query("SELECT 1");

const app = createApp({ pool, sessionSecret });
const port = Number(process.env.PORT || 3000);
const server = app.listen(port, () => {
  console.log(`Server running on port ${port}`);
});

async function shutdown() {
  server.close(async (error) => {
    if (error) {
      console.error("Error closing HTTP server", error);
      process.exitCode = 1;
    }

    await pool.end();
  });
}

process.once("SIGINT", shutdown);
process.once("SIGTERM", shutdown);
