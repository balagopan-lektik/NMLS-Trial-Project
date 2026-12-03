import express from "express";
import bcrypt from "bcrypt";
import session from "express-session";
import connectPgSimple from "connect-pg-simple";

const sessionLifetimeMs = 8 * 60 * 60 * 1000;
const sessionLifetimeSeconds = sessionLifetimeMs / 1000;
const sessionRoles = ["admin", "general", "individual", "company"];
const PgSessionStore = connectPgSimple(session);

export function createSessionMiddleware({ pool, sessionSecret }) {
  if (!pool || typeof pool.query !== "function") {
    throw new Error("A PostgreSQL pool is required");
  }
  if (typeof sessionSecret !== "string" || Buffer.byteLength(sessionSecret) < 32) {
    throw new Error("SESSION_SECRET must contain at least 32 bytes");
  }

  return session({
    store: new PgSessionStore({
      pool,
      tableName: "user_sessions",
      createTableIfMissing: true,
      ttl: sessionLifetimeSeconds,
    }),
    secret: sessionSecret,
    resave: false,
    saveUninitialized: false,
    cookie: {
      httpOnly: true,
      sameSite: "lax",
      secure: process.env.NODE_ENV === "production",
      maxAge: sessionLifetimeMs,
    },
  });
}

function destroySession(req) {
  return new Promise((resolve, reject) => {
    req.session.destroy((error) => (error ? reject(error) : resolve()));
  });
}

function clearSessionCookie(res) {
  res.clearCookie("connect.sid", {
    path: "/",
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
  });
}

export function requireRoles(pool, allowedRoles = []) {
  if (!pool || typeof pool.query !== "function") {
    throw new Error("A PostgreSQL pool is required");
  }

  const isConfigured =
    Array.isArray(allowedRoles) &&
    allowedRoles.length > 0 &&
    allowedRoles.every((role) => sessionRoles.includes(role));
  const roleAllowlist = isConfigured ? new Set(allowedRoles) : null;

  return async (req, res, next) => {
    if (!roleAllowlist) {
      return res.sendStatus(403);
    }
    if (!Number.isInteger(req.session.userId) || req.session.userId <= 0) {
      return res.redirect("/");
    }

    try {
      const result = await pool.query(
        "SELECT role FROM users WHERE id = $1",
        [req.session.userId]
      );
      const user = result.rows[0];

      if (!user) {
        await destroySession(req);
        clearSessionCookie(res);
        return res.redirect("/");
      }
      if (!sessionRoles.includes(user.role) || !roleAllowlist.has(user.role)) {
        return res.sendStatus(403);
      }

      req.authenticatedUser = { id: req.session.userId, role: user.role };
      return next();
    } catch (error) {
      return next(error);
    }
  };
}

export function createApp({ pool, sessionSecret }) {
  const app = express();
  app.set("view engine", "ejs");
  app.use(express.urlencoded({ extended: false, limit: "10kb" }));
  app.use(express.static("public"));
  app.use(createSessionMiddleware({ pool, sessionSecret }));

  app.get("/", (req, res) => {
    res.render("login.ejs", { error: null });
  });

  app.get("/register", (req, res) => {
    res.render("register.ejs", { error: null });
  });

  app.post("/register", async (req, res, next) => {
    try {
      const { username, password } = req.body;

      if (
        typeof username !== "string" ||
        !username.trim() ||
        typeof password !== "string" ||
        password.length === 0
      ) {
        return res.status(400).render("register.ejs", {
          error: "Username and password are required",
        });
      }

      const hash = await bcrypt.hash(password, 10);
      const result = await pool.query(
        "INSERT INTO users (username_, password_, role) VALUES ($1, $2, 'general') ON CONFLICT (username_) DO NOTHING RETURNING id",
        [username, hash]
      );

      if (result.rowCount === 0) {
        return res.status(409).render("register.ejs", {
          error: "Username already exists. Please choose another one.",
        });
      }

      return res.redirect("/");
    } catch (error) {
      return next(error);
    }
  });

  app.post("/login", async (req, res, next) => {
    try {
      const { username, password } = req.body;

      if (typeof username !== "string" || typeof password !== "string") {
        return res.status(401).render("login.ejs", {
          error: "Invalid username or password",
        });
      }

      const result = await pool.query(
        "SELECT id, username_, password_, role FROM users WHERE username_ = $1",
        [username]
      );
      const user = result.rows[0];

      if (
        !user ||
        typeof user.password_ !== "string" ||
        !(await bcrypt.compare(password, user.password_))
      ) {
        return res.status(401).render("login.ejs", {
          error: "Invalid username or password",
        });
      }

      await new Promise((resolve, reject) => {
        req.session.regenerate((error) => (error ? reject(error) : resolve()));
      });
      req.session.userId = user.id;
      return res.redirect("/dashboard");
    } catch (error) {
      return next(error);
    }
  });

  app.get(
    "/dashboard",
    requireRoles(pool, sessionRoles),
    (req, res) =>
      res.render("loggedin.ejs", {
        user_role: req.authenticatedUser.role,
      })
  );

  app.post("/logout", async (req, res, next) => {
    try {
      await destroySession(req);
      clearSessionCookie(res);
      return res.redirect("/");
    } catch (error) {
      return next(error);
    }
  });

  return app;
}

export { sessionRoles };
