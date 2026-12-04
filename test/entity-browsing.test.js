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
const companyNmlsIds = [`BROWSEC1_${suffix}`, `BROWSEC2_${suffix}`];
const individualNameRecord = `IND_NORMALIZED_NAME_${suffix}`;
const individualLicenseNumber = `IND_LICENSE_${suffix}`;
const individualNewestLicenseNumber = `IND_LICENSE_NEWEST_${suffix}`;
const individualExpiredLicenseNumber = `IND_LICENSE_EXPIRED_${suffix}`;
const individualExtraLicenseNumbers = Array.from(
  { length: 4 },
  (_, index) => `IND_LICENSE_EXTRA_${index + 1}_${suffix}`
);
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
const companyPriorTradeName = `CO_PRIOR_TRADE_${suffix}`;
const companyPriorLegalName = `CO_PRIOR_LEGAL_${suffix}`;
const sponsoredMlos = 3779;
const fiscalYearEnd = "12/31";
const formedIn = "Michigan, United States";
const businessStructure = "Limited Liability Company";
const activeBranchCount = 17;
const inactiveBranchCount = 4;
const branchesUrl = `/EntityDetails.aspx/Branches/${companyNmlsIds[0]}`;
const regulatorName = `REGULATOR_${suffix}`;
const agentCompanyName = `AGENT_COMPANY_${suffix}`;
const companyLicenseNumber = `CO_LICENSE_${suffix}`;
const companyNewestLicenseNumber = `CO_LICENSE_NEWEST_${suffix}`;
const companyInactiveLicenseNumber = `CO_LICENSE_INACTIVE_${suffix}`;
const companyExtraLicenseNumbers = Array.from(
  { length: 4 },
  (_, index) => `CO_LICENSE_EXTRA_${index + 1}_${suffix}`
);
const companyLicenseTradeName = `CO_LICENSE_TRADE_NAME_${suffix}`;
const companyLicenseStatus = `CO_LICENSE_STATUS_${suffix}`;
const companyActionTitle = `CO_ACTION_${suffix}`;
const companyLicenseRecordId = randomInt(900_000_000_000, 999_999_999_999);
const sessionIds = new Set();
let userId;
let individualId;
let emptyIndividualId;
let companyId;
let emptyCompanyId;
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
  emptyIndividualId = individualResult.rows[1].id;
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
  const individualLicenseFixtures = [
     {
       licenseNumber: individualNewestLicenseNumber,
       status: "Approved",
       issueDate: "2022-01-01",
       expirationDate: "2032-01-01",
     },
     {
       licenseNumber: individualExpiredLicenseNumber,
       status: "Expired",
       issueDate: "2025-01-01",
       expirationDate: "2035-01-01",
     },
     ...individualExtraLicenseNumbers.map((licenseNumber, index) => ({
       licenseNumber,
       status: "Approved",
       issueDate: `${2021 - index}-01-01`,
       expirationDate: `${2031 - index}-01-01`,
     })),
  ];
  for (const fixture of individualLicenseFixtures) {
     await pool.query(
       `INSERT INTO individual_licenses (
          individual_id, regulator_name, license_type, license_status,
          license_number, original_issue_date, expiration_date
        )
        VALUES ($1, 'Test Individual Regulator', 'Test License', $2, $3, $4, $5)`,
       [
         individualId,
         fixture.status,
         fixture.licenseNumber,
         fixture.issueDate,
         fixture.expirationDate,
       ]
     );
  }

  const companyResult = await pool.query(
    `INSERT INTO companies (
       nmls_id, legal_name, trade_name, phone, fax, website,
       street_address, mailing_address, toll_free_number, email,
       sponsored_mlos, fiscal_year_end, formed_in, date_formed,
       business_structure, has_regulatory_actions,
       active_branch_count, inactive_branch_count, branches_url
     )
     VALUES (
       $1, 'Entity Browse Test Company', $2, $3, $4, $5, $6, $7, $8, $9,
       $10, $11, $12, DATE '1985-06-21', $13, TRUE, $14, $15, $16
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
      sponsoredMlos,
      fiscalYearEnd,
      formedIn,
      businessStructure,
      activeBranchCount,
      inactiveBranchCount,
      branchesUrl,
    ]
  );
  companyId = companyResult.rows[0].id;
  const emptyCompanyResult = await pool.query(
    `INSERT INTO companies (nmls_id, legal_name, has_regulatory_actions)
     VALUES ($1, 'Company Without Branch Data', FALSE)
     RETURNING id`,
    [companyNmlsIds[1]]
  );
  emptyCompanyId = emptyCompanyResult.rows[0].id;
  await pool.query(
    `INSERT INTO company_names (company_id, name, name_type)
     VALUES
       ($1, $2, 'OTHER_TRADE'),
       ($1, $3, 'PRIOR_OTHER_TRADE'),
       ($1, $4, 'PRIOR_LEGAL')`,
    [companyId, companyNameRecord, companyPriorTradeName, companyPriorLegalName]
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
    `INSERT INTO company_licenses (
       company_id, nmls_license_record_id, regulator_id, license_name,
       license_number, authorized_to_conduct_business, is_active,
       original_issue_date, license_status, status_date
     )
     VALUES
       ($1, $2, $3, 'Test Company License', $4, TRUE, TRUE,
        DATE '2022-01-01', 'Approved', DATE '2024-01-01'),
       ($1, $5, $3, 'Test Company License', $6, FALSE, FALSE,
        DATE '2025-01-01', 'Expired', DATE '2026-01-01')`,
    [
      companyId,
      companyLicenseRecordId + 1,
      regulatorResult.rows[0].id,
      companyNewestLicenseNumber,
      companyLicenseRecordId + 2,
      companyInactiveLicenseNumber,
    ]
  );
  for (const [index, licenseNumber] of companyExtraLicenseNumbers.entries()) {
    await pool.query(
      `INSERT INTO company_licenses (
         company_id, nmls_license_record_id, regulator_id, license_name,
         license_number, authorized_to_conduct_business, is_active,
         original_issue_date, license_status, status_date
       )
       VALUES ($1, $2, $3, 'Test Company License', $4, TRUE, TRUE,
               $5, 'Approved', $6)`,
      [
        companyId,
        companyLicenseRecordId + 3 + index,
        regulatorResult.rows[0].id,
        licenseNumber,
        `${2020 - index}-01-01`,
        `${2023 - index}-01-01`,
      ]
    );
  }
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
  assert.ok(html.includes("<dt>Phone:</dt>"));
  assert.ok(html.includes('<a href="#RegulatoryActions">Yes</a>'));
  for (const hiddenValue of [
    "Ada",
    "individual_id",
    "created_at",
    individualLicenseNumber,
    individualNewestLicenseNumber,
    "Employment History",
    "State Licenses and Registrations",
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
    companyNameRecord,
    companyPriorTradeName,
    companyPriorLegalName,
    "sponsored_mlos",
    "Regulatory Actions",
    "created_at",
    companyLicenseNumber,
    companyNewestLicenseNumber,
    companyActionTitle,
    branchesUrl,
  ]) {
    assert.equal(html.includes(hiddenValue), false);
  }
  assert.equal(html.includes("Branch Summary"), false);
  assert.equal(html.includes(`<dd>${activeBranchCount}</dd>`), false);
  assert.equal(html.includes(`<dd>${inactiveBranchCount}</dd>`), false);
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

test("admin license lists show five prioritized records and disclose the rest", async () => {
  const cookie = await loginAs("admin");
  const individualResponse = await fetch(
    `${appUrl}/individuals/${individualId}`,
    { headers: { cookie } }
  );
  const individualHtml = await individualResponse.text();
  const individualDisclosure = individualHtml.indexOf(
    '<details class="profile-disclosure license-expansion">'
  );
  assert.notEqual(individualDisclosure, -1);
  assert.ok(
    individualHtml.indexOf(individualExtraLicenseNumbers[2]) <
      individualDisclosure
  );
  assert.ok(
    individualDisclosure <
      individualHtml.indexOf(individualExtraLicenseNumbers[3])
  );

  const companyResponse = await fetch(`${appUrl}/companies/${companyId}`, {
    headers: { cookie },
  });
  const companyHtml = await companyResponse.text();
  const companyDisclosure = companyHtml.indexOf(
    '<details class="profile-disclosure license-expansion">'
  );
  assert.notEqual(companyDisclosure, -1);
  assert.ok(companyHtml.indexOf(companyExtraLicenseNumbers[2]) < companyDisclosure);
  assert.ok(
    companyDisclosure < companyHtml.indexOf(companyExtraLicenseNumbers[3])
  );
});

test("admin profiles omit missing fields and empty related sections", async () => {
  const cookie = await loginAs("admin");
  const individualResponse = await fetch(
    `${appUrl}/individuals/${emptyIndividualId}`,
    { headers: { cookie } }
  );
  assert.equal(individualResponse.status, 200);
  const individualHtml = await individualResponse.text();
  assert.ok(individualHtml.includes(individualNmlsIds[1]));
  assert.equal(individualHtml.includes("Not provided"), false);
  assert.equal(individualHtml.includes("Employment History"), false);
  assert.equal(
    individualHtml.includes("State Licenses and Registrations"),
    false
  );
  assert.ok(individualHtml.includes("None posted in NMLS"));
  assert.equal(individualHtml.includes('id="RegulatoryActions"'), false);

  const emptyCompanyResponse = await fetch(
    `${appUrl}/companies/${emptyCompanyId}`,
    { headers: { cookie } }
  );
  assert.equal(emptyCompanyResponse.status, 200);
  const emptyCompanyHtml = await emptyCompanyResponse.text();
  assert.equal(emptyCompanyHtml.includes("Branch Summary"), false);
  assert.ok(emptyCompanyHtml.includes("None posted in NMLS"));
  assert.equal(emptyCompanyHtml.includes('id="RegulatoryActions"'), false);
});

test("admin company profiles disclose stored branch summary without locations", async () => {
  const cookie = await loginAs("admin");
  const response = await fetch(`${appUrl}/companies/${companyId}`, {
    headers: { cookie },
  });
  assert.equal(response.status, 200);
  const html = await response.text();
  const branchSummary = html.match(
    /<section class="profile-card branch-summary">([\s\S]*?)<\/section>/
  );
  assert.ok(branchSummary);
  assert.ok(branchSummary[1].includes("<details class=\"profile-disclosure\">"));
  assert.ok(branchSummary[1].includes(`<dd>${activeBranchCount}</dd>`));
  assert.ok(branchSummary[1].includes(`<dd>${inactiveBranchCount}</dd>`));
  assert.ok(
    branchSummary[1].includes(
      `href="https://www.nmlsconsumeraccess.org${branchesUrl}"`
    )
  );
  assert.equal(branchSummary[1].includes("View all locations"), false);
});

test("admin details include all stored entity fields and related records", async () => {
  const cookie = await loginAs("admin");
  const individualResponse = await fetch(
    `${appUrl}/individuals/${individualId}`,
    { headers: { cookie } }
  );
  assert.equal(individualResponse.status, 200);
  const individualHtml = await individualResponse.text();
  const employmentDisclosure = individualHtml.match(
    /<details class="profile-card profile-disclosure">\s*<summary>Employment History<\/summary>([\s\S]*?)<\/details>/
  );
  assert.ok(employmentDisclosure);
  assert.ok(employmentDisclosure[1].includes(employmentStatus));
  assert.ok(
    individualHtml.indexOf(individualNewestLicenseNumber) <
      individualHtml.indexOf(individualLicenseNumber),
    "newer approved individual licenses should precede older active licenses"
  );
  assert.ok(
    individualHtml.indexOf(individualLicenseNumber) <
      individualHtml.indexOf(individualExpiredLicenseNumber),
    "approved individual licenses should precede more recently dated expired licenses"
  );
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
  assert.ok(individualHtml.includes("profile-basic-grid--three"));
  assert.ok(individualHtml.includes("<dt>Other Names:</dt>"));

  const companyResponse = await fetch(`${appUrl}/companies/${companyId}`, {
    headers: { cookie },
  });
  assert.equal(companyResponse.status, 200);
  const companyHtml = await companyResponse.text();
  assert.equal(companyHtml.includes("Not provided"), false);
  assert.ok(
    companyHtml.indexOf(companyNewestLicenseNumber) <
      companyHtml.indexOf(companyLicenseNumber),
    "newer active company licenses should precede older active licenses"
  );
  assert.ok(
    companyHtml.indexOf(companyLicenseNumber) <
      companyHtml.indexOf(companyInactiveLicenseNumber),
    "active company licenses should precede more recently dated inactive licenses"
  );
  for (const value of [
    companyAdminOnly,
    companyNameRecord,
    companyPriorTradeName,
    companyPriorLegalName,
    companyLicenseNumber,
    regulatorName,
    agentCompanyName,
    companyLicenseTradeName,
    companyLicenseStatus,
    companyActionTitle,
    individualNmlsIds[0],
    employmentStatus,
    "3,779",
    fiscalYearEnd,
    formedIn,
    "06/21/1985",
    businessStructure,
  ]) {
    assert.ok(companyHtml.includes(value), `expected ${value} in admin company details`);
  }
  assert.ok(companyHtml.includes('<a href="#RegulatoryActions">Yes</a>'));
  assert.ok(companyHtml.includes("profile-basic-grid--company-contact"));
  assert.ok(companyHtml.includes("profile-basic-grid--four"));
  assert.ok(companyHtml.includes("profile-basic-grid--five"));
  assert.ok(companyHtml.includes('id="RegulatoryActions"'));
});
