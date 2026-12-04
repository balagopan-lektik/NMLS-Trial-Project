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

function isPositiveDatabaseId(value) {
  return typeof value === "string" && /^[1-9]\d*$/.test(value);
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
    async (req, res, next) => {
      try {
        const role = req.authenticatedUser.role;
        const showIndividuals = ["admin", "general", "individual"].includes(role);
        const showCompanies = ["admin", "general", "company"].includes(role);
        const [individualResult, companyResult] = await Promise.all([
          showIndividuals
            ? pool.query(
                `SELECT id, nmls_id,
                        concat_ws(
                          ' ',
                          NULLIF(btrim(first_name), ''),
                          NULLIF(btrim(middle_name), ''),
                          NULLIF(btrim(last_name), '')
                        ) AS display_name
                 FROM individuals
                 ORDER BY last_name NULLS LAST, first_name NULLS LAST, id`
              )
            : Promise.resolve({ rows: [] }),
          showCompanies
            ? pool.query(
                `SELECT id, nmls_id, legal_name
                 FROM companies
                 ORDER BY legal_name, id`
              )
            : Promise.resolve({ rows: [] }),
        ]);

        return res.render("loggedin.ejs", {
          user_role: role,
          show_individuals: showIndividuals,
          show_companies: showCompanies,
          individuals: individualResult.rows,
          companies: companyResult.rows,
        });
      } catch (error) {
        return next(error);
      }
    }
  );

  app.get(
    "/individuals/:id",
    requireRoles(pool, ["admin", "general", "individual"]),
    async (req, res, next) => {
      if (!isPositiveDatabaseId(req.params.id)) {
        return res.sendStatus(404);
      }

      try {
        const isAdmin = req.authenticatedUser.role === "admin";
        const individualResult = await pool.query(
          isAdmin
            ? "SELECT * FROM individuals WHERE id = $1"
            : `SELECT nmls_id, phone, fax, other_names,
                      prior_other_names, prior_legal_names
               FROM individuals
               WHERE id = $1`,
          [req.params.id]
        );
        const individual = individualResult.rows[0];
        if (!individual) {
          return res.sendStatus(404);
        }

        const [actionResult, nameResult, licenseResult, employmentResult] =
          await Promise.all([
            pool.query(
              isAdmin
                ? `SELECT * FROM individual_regulatory_actions
                   WHERE individual_id = $1
                   ORDER BY issue_date NULLS LAST, id`
                : `SELECT action_source, authority_type, action_type,
                          issue_date, summary, source_url
                   FROM individual_regulatory_actions
                   WHERE individual_id = $1
                   ORDER BY issue_date NULLS LAST, id`,
              [req.params.id]
            ),
            isAdmin
              ? pool.query(
                  `SELECT * FROM individual_names
                   WHERE individual_id = $1
                   ORDER BY name_type, name, id`,
                  [req.params.id]
                )
              : Promise.resolve({ rows: [] }),
            isAdmin
              ? pool.query(
                  `SELECT * FROM individual_licenses
                   WHERE individual_id = $1
                 ORDER BY
                   CASE
                     WHEN lower(license_status) IN ('approved', 'active')
                       THEN 0
                     ELSE 1
                   END,
                   GREATEST(original_issue_date, expiration_date) DESC NULLS LAST,
                   id`,
                  [req.params.id]
                )
              : Promise.resolve({ rows: [] }),
            isAdmin
              ? pool.query(
                  `SELECT er.*, c.nmls_id AS company_nmls_id,
                          c.legal_name AS company_legal_name
                   FROM employment_relationships er
                   JOIN companies c ON c.id = er.company_id
                   WHERE er.individual_id = $1
                   ORDER BY er.start_date NULLS LAST, er.id`,
                  [req.params.id]
                )
              : Promise.resolve({ rows: [] }),
          ]);

        return res.render("individual-detail.ejs", {
          user_role: req.authenticatedUser.role,
          individual,
          regulatory_actions: actionResult.rows,
          related: isAdmin
            ? {
                names: nameResult.rows,
                licenses: licenseResult.rows,
                employment_relationships: employmentResult.rows,
              }
            : {},
        });
      } catch (error) {
        return next(error);
      }
    }
  );

  app.get(
    "/companies/:id",
    requireRoles(pool, ["admin", "general", "company"]),
    async (req, res, next) => {
      if (!isPositiveDatabaseId(req.params.id)) {
        return res.sendStatus(404);
      }

      try {
        const isAdmin = req.authenticatedUser.role === "admin";
        const companyResult = await pool.query(
          isAdmin
            ? "SELECT * FROM companies WHERE id = $1"
            : `SELECT nmls_id, street_address, mailing_address, phone,
                      toll_free_number, fax, website, email
               FROM companies
               WHERE id = $1`,
          [req.params.id]
        );
        const company = companyResult.rows[0];
        if (!company) {
          return res.sendStatus(404);
        }

        const related = {};
        if (isAdmin) {
          const [
            nameResult,
            licenseResult,
            tradeNameResult,
            statusHistoryResult,
            regulatoryActionResult,
            employmentResult,
          ] = await Promise.all([
            pool.query(
              `SELECT * FROM company_names
               WHERE company_id = $1
               ORDER BY name_type, name, id`,
              [req.params.id]
            ),
            pool.query(
              `SELECT cl.*, r.name AS regulator_name,
                      r.home_url AS regulator_home_url,
                      r.complaint_url AS regulator_complaint_url,
                      ra.company_name AS agent_company_name,
                      ra.agent_name, ra.title AS agent_title,
                      ra.address AS agent_address, ra.phone AS agent_phone,
                      ra.fax AS agent_fax
               FROM company_licenses cl
               JOIN regulators r ON r.id = cl.regulator_id
               LEFT JOIN resident_agents ra ON ra.id = cl.resident_agent_id
               WHERE cl.company_id = $1
               ORDER BY cl.is_active DESC,
                        GREATEST(cl.status_date, cl.original_issue_date)
                          DESC NULLS LAST,
                        cl.id`,
              [req.params.id]
            ),
            pool.query(
              `SELECT cltn.*, cl.license_name, cl.license_number,
                      cl.nmls_license_record_id
               FROM company_license_trade_names cltn
               JOIN company_licenses cl ON cl.id = cltn.company_license_id
               WHERE cl.company_id = $1
               ORDER BY cl.id, cltn.trade_name`,
              [req.params.id]
            ),
            pool.query(
              `SELECT clsh.*, cl.license_name, cl.license_number,
                      cl.nmls_license_record_id
               FROM company_license_status_history clsh
               JOIN company_licenses cl
                 ON cl.id = clsh.company_license_id
               WHERE cl.company_id = $1
               ORDER BY cl.id, clsh.start_date`,
              [req.params.id]
            ),
            pool.query(
              `SELECT * FROM company_regulatory_actions
               WHERE company_id = $1
               ORDER BY action_date NULLS LAST, id`,
              [req.params.id]
            ),
            pool.query(
              `SELECT er.*, i.nmls_id AS individual_nmls_id,
                      concat_ws(
                        ' ',
                        NULLIF(btrim(i.first_name), ''),
                        NULLIF(btrim(i.middle_name), ''),
                        NULLIF(btrim(i.last_name), '')
                      ) AS individual_name
               FROM employment_relationships er
               JOIN individuals i ON i.id = er.individual_id
               WHERE er.company_id = $1
               ORDER BY er.start_date NULLS LAST, er.id`,
              [req.params.id]
            ),
          ]);

          Object.assign(related, {
            names: nameResult.rows,
            licenses: licenseResult.rows,
            license_trade_names: tradeNameResult.rows,
            license_status_history: statusHistoryResult.rows,
            regulatory_actions: regulatoryActionResult.rows,
            employment_relationships: employmentResult.rows,
          });
        }

        return res.render("company-detail.ejs", {
          user_role: req.authenticatedUser.role,
          company,
          related,
        });
      } catch (error) {
        return next(error);
      }
    }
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
