import assert from "node:assert/strict";
import { once } from "node:events";
import { randomInt, randomUUID } from "node:crypto";
import bcrypt from "bcrypt";
import pg from "pg";
import { after, before, test } from "node:test";
import { createApp } from "../app.js";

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
const suffix = randomUUID().replaceAll("-", "");
const username = `entity_browse_${suffix}`;
const password = "entity-browse-test-password";
const individualNmlsIds = [`BROWSEI1_${suffix}`, `BROWSEI2_${suffix}`];
const companyNmlsIds = [`BROWSEC1_${suffix}`];
const individualNameRecord = `IND_NORMALIZED_NAME_${suffix}`;
const individualLicenseNumber = `IND_LICENSE_${suffix}`;
const employmentStatus = `EMPLOYMENT_STATUS_${suffix}`;
const individualPhone = `IND_PHONE_${suffix}`;
const individualFax = `IND_FAX_${suffix}`;
const otherNames = `IND_OTHER_NAMES_${suffix}`;
const priorOtherNames = `IND_PRIOR_OTHER_NAMES_${suffix}`;
const priorLegalNames = `IND_PRIOR_LEGAL_NAMES_${suffix}`;
const individualActionSummary = `IND_REG_ACTION_${suffix}`;
const companyPhone = `CO_PHONE_${suffix}`;
const companyFax = `CO_FAX_${suffix}`;
const streetAddress = `CO_STREET_${suffix}`;
const mailingAddress = `CO_MAILING_${suffix}`;
const tollFreeNumber = `CO_TOLL_FREE_${suffix}`;
const website = `https://company-${suffix}.example.test`;
const email = `browse-${suffix}@example.test`;
const companyAdminOnly = `CO_ADMIN_ONLY_${suffix}`;
const companyNameRecord = `CO_NORMALIZED_NAME_${suffix}`;
const regulatorName = `REGULATOR_${suffix}`;
const agentCompanyName = `AGENT_COMPANY_${suffix}`;
const companyLicenseNumber = `CO_LICENSE_${suffix}`;
const companyLicenseTradeName = `CO_LICENSE_TRADE_NAME_${suffix}`;
const companyLicenseStatus = `CO_LICENSE_STATUS_${suffix}`;
const companyActionTitle = `CO_ACTION_${suffix}`;
const companyLicenseRecordId = randomInt(900_000_000_000, 999_999_999_999);
const sessionIds = new Set();
let userId;
let individualId;
let companyId;
let server;
let appUrl;

function listen(application) {
  const listener = application.listen(0, "127.0.0.1");
  return once(listener, "listening").then(() => listener);
}

async function loginAs(role) {
  await pool.query("UPDATE users SET role = $1 WHERE id = $2", [role, userId]);
  const response = await fetch(`${appUrl}/login`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username, password }),
    redirect: "manual",
  });
  assert.equal(response.status, 302);
  const cookie = response.headers.get("set-cookie")?.split(";", 1)[0];
  assert.ok(cookie, "successful login should set a session cookie");
  const signedSessionId = decodeURIComponent(cookie.split("=", 2)[1]);
  sessionIds.add(signedSessionId.slice(2).split(".", 1)[0]);
  return cookie;
}

before(async () => {
  await pool.query("SELECT 1");
  const passwordHash = await bcrypt.hash(password, 10);
  const userResult = await pool.query(
    `INSERT INTO users (username_, password_, role)
     VALUES ($1, $2, 'general')
     RETURNING id`,
    [username, passwordHash]
  );
  userId = userResult.rows[0].id;

  const individualResult = await pool.query(
    `INSERT INTO individuals (
       nmls_id, first_name, middle_name, last_name, other_names,
       prior_other_names, prior_legal_names, phone, fax
     )
     VALUES
       ($1, 'Ada', 'Lovelace', 'One', $3, $4, $5, $6, $7),
       ($2, 'Grace', NULL, 'Two', NULL, NULL, NULL, NULL, NULL)
     RETURNING id`,
    [
      ...individualNmlsIds,
      otherNames,
      priorOtherNames,
      priorLegalNames,
      individualPhone,
      individualFax,
    ]
  );
  individualId = individualResult.rows[0].id;
  await pool.query(
    `INSERT INTO individual_regulatory_actions (
       individual_id, action_source, authority_type, action_type,
       issue_date, summary, source_url
     )
     VALUES ($1, 'Test Source', 'Test Authority', 'Test Action', DATE '2025-01-02', $2, 'https://action.example.test')`,
    [individualId, individualActionSummary]
  );
  await pool.query(
    `INSERT INTO individual_names (individual_id, name, name_type)
     VALUES ($1, $2, 'OTHER')`,
    [individualId, individualNameRecord]
  );
  await pool.query(
    `INSERT INTO individual_licenses (
       individual_id, regulator_name, license_type, license_status,
       license_number, original_issue_date, expiration_date
     )
     VALUES (
       $1, 'Test Individual Regulator', 'Test License', 'Active',
       $2, DATE '2020-01-01', DATE '2030-01-01'
     )`,
    [individualId, individualLicenseNumber]
  );

  const companyResult = await pool.query(
    `INSERT INTO companies (
       nmls_id, legal_name, trade_name, phone, fax, website,
       street_address, mailing_address, toll_free_number, email
     )
     VALUES (
       $1, 'Entity Browse Test Company', $2, $3, $4, $5, $6, $7, $8, $9
     )
     RETURNING id`,
    [
      companyNmlsIds[0],
      companyAdminOnly,
      companyPhone,
      companyFax,
      website,
      streetAddress,
      mailingAddress,
      tollFreeNumber,
      email,
    ]
  );
  companyId = companyResult.rows[0].id;
  await pool.query(
    `INSERT INTO company_names (company_id, name, name_type)
     VALUES ($1, $2, 'OTHER_TRADE')`,
    [companyId, companyNameRecord]
  );

  const regulatorResult = await pool.query(
    `INSERT INTO regulators (name, home_url, complaint_url)
     VALUES ($1, 'https://regulator.example.test', 'https://complaints.example.test')
     RETURNING id`,
    [regulatorName]
  );
  const agentResult = await pool.query(
    `INSERT INTO resident_agents (company_name, title, address, phone, fax)
     VALUES ($1, 'Registered Agent', 'Agent Address', 'Agent Phone', 'Agent Fax')
     RETURNING id`,
    [agentCompanyName]
  );
  const licenseResult = await pool.query(
    `INSERT INTO company_licenses (
       company_id, nmls_license_record_id, regulator_id, resident_agent_id,
       license_name, license_number, authorized_to_conduct_business, is_active,
       original_issue_date, license_status, status_date, renewed_through
     )
     VALUES (
       $1, $2, $3, $4, 'Test Company License', $5, TRUE, TRUE,
       DATE '2020-01-01', 'Approved', DATE '2020-01-01', 2027
     )
     RETURNING id`,
    [
      companyId,
      companyLicenseRecordId,
      regulatorResult.rows[0].id,
      agentResult.rows[0].id,
      companyLicenseNumber,
    ]
  );
  const companyLicenseId = licenseResult.rows[0].id;
  await pool.query(
    `INSERT INTO company_license_trade_names (company_license_id, trade_name)
     VALUES ($1, $2)`,
    [companyLicenseId, companyLicenseTradeName]
  );
  await pool.query(
    `INSERT INTO company_license_status_history (
       company_license_id, start_date, end_status_label,
       authorized_to_conduct_business
     )
     VALUES ($1, DATE '2020-01-01', $2, TRUE)`,
    [companyLicenseId, companyLicenseStatus]
  );
  await pool.query(
    `INSERT INTO company_regulatory_actions (
       company_id, regulator_name, regulator_url, action_type,
       document_title, document_url
     )
     VALUES ($1, $2, 'https://regulator.example.test/action', $3, $3, 'https://action.example.test/company')`,
    [companyId, regulatorName, companyActionTitle]
  );
  await pool.query(
    `INSERT INTO employment_relationships (
       company_id, individual_id, authorization_status, is_active
     )
     VALUES ($1, $2, $3, TRUE)`,
    [companyId, individualId, employmentStatus]
  );

  server = await listen(app);
  appUrl = `http://127.0.0.1:${server.address().port}`;
});

after(async () => {
  if (sessionIds.size > 0) {
    await pool.query("DELETE FROM user_sessions WHERE sid = ANY($1)", [
      [...sessionIds],
    ]);
  }
  await pool.query("DELETE FROM individuals WHERE nmls_id = ANY($1)", [
    individualNmlsIds,
  ]);
  await pool.query("DELETE FROM companies WHERE nmls_id = ANY($1)", [
    companyNmlsIds,
  ]);
  await pool.query("DELETE FROM regulators WHERE name = $1", [regulatorName]);
  await pool.query("DELETE FROM resident_agents WHERE company_name = $1", [
    agentCompanyName,
  ]);
  if (userId !== undefined) {
    await pool.query("DELETE FROM users WHERE id = $1", [userId]);
  }
  if (server) {
    await new Promise((resolve, reject) => {
      server.close((error) => (error ? reject(error) : resolve()));
    });
  }
  await pool.end();
});

test("dashboard lists all entity categories permitted for each role", async () => {
  const roleExpectations = [
    { role: "admin", individuals: true, companies: true },
    { role: "general", individuals: true, companies: true },
    { role: "individual", individuals: true, companies: false },
    { role: "company", individuals: false, companies: true },
  ];

  for (const expected of roleExpectations) {
    const cookie = await loginAs(expected.role);
    const response = await fetch(`${appUrl}/dashboard`, { headers: { cookie } });
    assert.equal(response.status, 200);
    const html = await response.text();

    for (const nmlsId of individualNmlsIds) {
      assert.equal(html.includes(nmlsId), expected.individuals);
    }
    for (const nmlsId of companyNmlsIds) {
      assert.equal(html.includes(nmlsId), expected.companies);
    }
    assert.equal(html.includes("Ada Lovelace One"), expected.individuals);
    assert.equal(
      html.includes('href="/individuals/'),
      expected.individuals
    );
    assert.equal(
      html.includes("Entity Browse Test Company"),
      expected.companies
    );
    assert.equal(
      html.includes('href="/companies/'),
      expected.companies
    );
  }
});

test("non-admin individual details contain only basic fields and regulatory actions", async () => {
  const cookie = await loginAs("general");
  const response = await fetch(`${appUrl}/individuals/${individualId}`, {
    headers: { cookie },
  });
  assert.equal(response.status, 200);
  const html = await response.text();

  for (const visibleValue of [
    individualNmlsIds[0],
    individualPhone,
    individualFax,
    otherNames,
    priorOtherNames,
    priorLegalNames,
    individualActionSummary,
  ]) {
    assert.ok(html.includes(visibleValue), `expected ${visibleValue} in details`);
  }
  for (const hiddenValue of [
    "Ada",
    "individual_id",
    "created_at",
  ]) {
    assert.equal(html.includes(hiddenValue), false);
  }
});

test("non-admin company details contain only the defined basic fields", async () => {
  const cookie = await loginAs("general");
  const response = await fetch(`${appUrl}/companies/${companyId}`, {
    headers: { cookie },
  });
  assert.equal(response.status, 200);
  const html = await response.text();

  for (const visibleValue of [
    companyNmlsIds[0],
    streetAddress,
    mailingAddress,
    companyPhone,
    tollFreeNumber,
    companyFax,
    website,
    email,
  ]) {
    assert.ok(html.includes(visibleValue), `expected ${visibleValue} in details`);
  }
  for (const hiddenValue of [
    "Entity Browse Test Company",
    companyAdminOnly,
    "sponsored_mlos",
    "created_at",
  ]) {
    assert.equal(html.includes(hiddenValue), false);
  }
});

test("individual and company roles cannot open the other entity type", async () => {
  const individualCookie = await loginAs("individual");
  const companyDenied = await fetch(`${appUrl}/companies/${companyId}`, {
    headers: { cookie: individualCookie },
  });
  assert.equal(companyDenied.status, 403);

  const companyCookie = await loginAs("company");
  const individualDenied = await fetch(
    `${appUrl}/individuals/${individualId}`,
    { headers: { cookie: companyCookie } }
  );
  assert.equal(individualDenied.status, 403);
});

test("admin details include all stored entity fields and related records", async () => {
  const cookie = await loginAs("admin");
  const individualResponse = await fetch(
    `${appUrl}/individuals/${individualId}`,
    { headers: { cookie } }
  );
  assert.equal(individualResponse.status, 200);
  const individualHtml = await individualResponse.text();
  for (const value of [
    "Ada",
    individualPhone,
    individualNameRecord,
    individualLicenseNumber,
    individualActionSummary,
    companyNmlsIds[0],
    employmentStatus,
  ]) {
    assert.ok(individualHtml.includes(value), `expected ${value} in admin individual details`);
  }

  const companyResponse = await fetch(`${appUrl}/companies/${companyId}`, {
    headers: { cookie },
  });
  assert.equal(companyResponse.status, 200);
  const companyHtml = await companyResponse.text();
  for (const value of [
    companyAdminOnly,
    companyNameRecord,
    companyLicenseNumber,
    regulatorName,
    agentCompanyName,
    companyLicenseTradeName,
    companyLicenseStatus,
    companyActionTitle,
    individualNmlsIds[0],
    employmentStatus,
  ]) {
    assert.ok(companyHtml.includes(value), `expected ${value} in admin company details`);
  }
});
