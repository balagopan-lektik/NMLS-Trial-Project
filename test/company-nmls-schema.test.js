import assert from "node:assert/strict";
import { randomInt, randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import { after, before, test } from "node:test";
import pg from "pg";

const databaseUrl = process.env.DATABASE_URL;
if (!databaseUrl) {
  throw new Error("DATABASE_URL must be set in .env.test");
}

const pool = new pg.Pool({ connectionString: databaseUrl });
const migrationPath = new URL(
  "../migrations/004_company_nmls_details.sql",
  import.meta.url
);
const suffix = randomUUID().replaceAll("-", "").slice(0, 12);
const testCompanyNmlsId = `TEST_CO_${suffix}`;
const testIndividualNmlsId = `TEST_IND_${suffix}`;
const testRegulatorName = `TestRegulator_${suffix}`;
const testAgentAddress = `100 Test Way #${suffix}, Detroit, MI 48226`;
const activeLicenseRecordId = 900_000_000_000 + randomInt(1, 9_000_000) * 2;
const inactiveLicenseRecordId = activeLicenseRecordId + 1;

let companyId;
let individualId;
let regulatorId;
let residentAgentId;

async function upsertRepresentativeCompany({ renewedThrough }) {
  const longTradeName = Array.from(
    { length: 12 },
    (_, i) => `Rocket Long Trade Name Variant Number ${i + 1}`
  ).join("; ");
  assert.ok(
    longTradeName.length > 255,
    "test fixture trade_name should exceed 255 characters"
  );

  const companyResult = await pool.query(
    `INSERT INTO companies (
       nmls_id, legal_name, trade_name, phone, fax, website,
       street_address, mailing_address, toll_free_number, email,
       sponsored_mlos, fiscal_year_end, formed_in, date_formed,
       stock_symbol, business_structure, has_regulatory_actions,
       active_branch_count, inactive_branch_count, branches_url
     )
     VALUES (
       $1, $2, $3, '800-555-0100', '855-555-0199', 'https://example.test',
       '1050 Woodward Avenue, Detroit, MI 48226',
       '1050 Woodward Avenue, Detroit, MI 48226',
       '800-555-0100', 'licensing@example.test',
       3779, '12/31', 'Michigan, United States', DATE '1985-06-21',
       NULL, 'Limited Liability Company', TRUE,
       79, 3728, '/EntityDetails.aspx/Branches/test'
     )
     ON CONFLICT (nmls_id) DO UPDATE SET
       legal_name = EXCLUDED.legal_name,
       trade_name = EXCLUDED.trade_name,
       email = EXCLUDED.email
     RETURNING id, trade_name`,
    [testCompanyNmlsId, `Test Mortgage Co ${suffix}`, longTradeName]
  );
  companyId = companyResult.rows[0].id;
  assert.equal(companyResult.rows[0].trade_name, longTradeName);

  await pool.query(
    `INSERT INTO company_names (company_id, name_type, name)
     VALUES
       ($1, 'OTHER_TRADE', 'Rocket Mortgage'),
       ($1, 'PRIOR_OTHER_TRADE', 'Quicken Loans'),
       ($1, 'PRIOR_LEGAL', 'Quicken Loans, LLC')
     ON CONFLICT (company_id, name_type, name) DO NOTHING`,
    [companyId]
  );

  const regResult = await pool.query(
    `INSERT INTO regulators (name, home_url, complaint_url)
     VALUES ($1, 'https://links.example.test/home', 'https://links.example.test/cc')
     ON CONFLICT (name) DO UPDATE SET
       home_url = EXCLUDED.home_url,
       complaint_url = EXCLUDED.complaint_url
     RETURNING id`,
    [testRegulatorName]
  );
  regulatorId = regResult.rows[0].id;

  await pool.query(
    `INSERT INTO resident_agents (company_name, agent_name, title, address, phone, fax)
     VALUES ('CT Corporation System', NULL, 'Registered Agent', $1, '313-555-0101', NULL)
     ON CONFLICT (
       COALESCE(company_name, ''),
       COALESCE(agent_name, ''),
       COALESCE(title, ''),
       COALESCE(address, ''),
       COALESCE(phone, ''),
       COALESCE(fax, '')
     ) DO NOTHING`,
    [testAgentAddress]
  );
  const agentLookup = await pool.query(
    `SELECT id FROM resident_agents
     WHERE COALESCE(company_name, '') = 'CT Corporation System'
       AND COALESCE(agent_name, '') = ''
       AND COALESCE(title, '') = 'Registered Agent'
       AND COALESCE(address, '') = $1
       AND COALESCE(phone, '') = '313-555-0101'
       AND COALESCE(fax, '') = ''`,
    [testAgentAddress]
  );
  assert.equal(agentLookup.rows.length, 1);
  residentAgentId = agentLookup.rows[0].id;

  const activeLicResult = await pool.query(
    `INSERT INTO company_licenses (
       company_id, nmls_license_record_id, regulator_id, resident_agent_id,
       license_name, license_number, authorized_to_conduct_business, is_active,
       original_issue_date, license_status, status_date, renewed_through
     )
     VALUES (
       $1, $2, $3, $4,
       'Mortgage Lender License', 'ML-1000', TRUE, TRUE,
       DATE '2009-11-10', 'Approved', DATE '2009-11-10', $5
     )
     ON CONFLICT (nmls_license_record_id) DO UPDATE SET
       renewed_through = EXCLUDED.renewed_through
     RETURNING id`,
    [companyId, activeLicenseRecordId, regulatorId, residentAgentId, renewedThrough]
  );
  const activeLicId = activeLicResult.rows[0].id;

  const inactiveLicResult = await pool.query(
    `INSERT INTO company_licenses (
       company_id, nmls_license_record_id, regulator_id, resident_agent_id,
       license_name, license_number, authorized_to_conduct_business, is_active,
       original_issue_date, license_status, status_date, renewed_through
     )
     VALUES (
       $1, $2, $3, $4,
       'Mortgage Broker License - OTN #1', NULL, FALSE, FALSE,
       DATE '2020-11-03', 'Voluntary Surrender', DATE '2025-09-18', NULL
     )
     ON CONFLICT (nmls_license_record_id) DO UPDATE SET
       license_status = EXCLUDED.license_status
     RETURNING id`,
    [companyId, inactiveLicenseRecordId, regulatorId, residentAgentId]
  );
  const inactiveLicId = inactiveLicResult.rows[0].id;

  await pool.query(
    `INSERT INTO company_license_trade_names (company_license_id, trade_name)
     VALUES ($1, 'Rocket Mortgage'), ($1, 'Rocket Pro'), ($2, 'Rocket Mortgage')
     ON CONFLICT (company_license_id, trade_name) DO NOTHING`,
    [activeLicId, inactiveLicId]
  );

  await pool.query(
    `INSERT INTO company_license_status_history (
       company_license_id, start_date, end_date, end_status_label, authorized_to_conduct_business
     )
     VALUES
       ($1, DATE '2009-11-10', NULL, 'Present', TRUE),
       ($2, DATE '2025-09-18', NULL, 'Not Currently Authorized', FALSE),
       ($2, DATE '2020-11-03', DATE '2025-09-17', NULL, TRUE)
     ON CONFLICT (company_license_id, start_date, authorized_to_conduct_business) DO UPDATE SET
       end_date = EXCLUDED.end_date,
       end_status_label = EXCLUDED.end_status_label`,
    [activeLicId, inactiveLicId]
  );

  await pool.query(
    `INSERT INTO company_regulatory_actions (
       company_id, regulator_name, regulator_url, action_type, action_date,
       multi_state_action_id, docket_number, document_title, document_url
     )
     VALUES
       ($1, $2, 'https://links.example.test/ra', 'Order - Settlement Agreement', DATE '2021-09-22',
        'M104096', 'MC-2018-04', 'Settlement Agreement', '/Artifact/Other.pdf?q=1'),
       ($1, $2, 'https://links.example.test/ra', 'Order - Administrative Notice', NULL,
        NULL, NULL, 'Notice', '/Artifact/Notice.pdf?q=2')
     ON CONFLICT (
       company_id,
       regulator_name,
       action_type,
       COALESCE(action_date, DATE '0001-01-01'),
       COALESCE(docket_number, '')
     ) DO UPDATE SET
       document_url = EXCLUDED.document_url`,
    [companyId, testRegulatorName]
  );

  return { activeLicId, inactiveLicId };
}

before(async () => {
  await pool.query("SELECT 1");
});

after(async () => {
  if (individualId !== undefined) {
    await pool.query("DELETE FROM individuals WHERE id = $1", [individualId]);
  }
  if (companyId !== undefined) {
    await pool.query("DELETE FROM companies WHERE id = $1", [companyId]);
  }
  if (regulatorId !== undefined) {
    await pool.query("DELETE FROM regulators WHERE id = $1", [regulatorId]);
  }
  if (residentAgentId !== undefined) {
    await pool.query("DELETE FROM resident_agents WHERE id = $1", [
      residentAgentId,
    ]);
  }
  await pool.end();
});

test("migration 004 applies idempotently and preserves omitted columns", async () => {
  const migrationSql = await readFile(migrationPath, "utf8");
  await pool.query(migrationSql);
  await pool.query(migrationSql);

  const companyCols = await pool.query(
    `SELECT column_name, data_type
     FROM information_schema.columns
     WHERE table_schema = 'public' AND table_name = 'companies'`
  );
  const companyColMap = new Map(
    companyCols.rows.map((row) => [row.column_name, row.data_type])
  );
  assert.equal(companyColMap.get("trade_name"), "text");
  assert.equal(companyColMap.has("page_title"), false);
  for (const expectedCol of [
    "street_address",
    "mailing_address",
    "toll_free_number",
    "email",
    "sponsored_mlos",
    "fiscal_year_end",
    "formed_in",
    "date_formed",
    "stock_symbol",
    "business_structure",
    "has_regulatory_actions",
    "active_branch_count",
    "inactive_branch_count",
    "branches_url",
  ]) {
    assert.equal(
      companyColMap.has(expectedCol),
      true,
      `companies should include ${expectedCol}`
    );
  }

  const individualLicenseCols = await pool.query(
    `SELECT column_name
     FROM information_schema.columns
     WHERE table_schema = 'public' AND table_name = 'individual_licenses'`
  );
  const indColNames = new Set(
    individualLicenseCols.rows.map((row) => row.column_name)
  );
  assert.equal(indColNames.has("issue_date"), false);
});

test("company data loads idempotently with deduplicated lookups and preserves individual relationships", async () => {
  const firstRun = await upsertRepresentativeCompany({ renewedThrough: 2026 });
  const secondRun = await upsertRepresentativeCompany({ renewedThrough: 2027 });

  assert.equal(secondRun.activeLicId, firstRun.activeLicId);
  assert.equal(secondRun.inactiveLicId, firstRun.inactiveLicId);

  const [
    namesCount,
    licensesRows,
    licenseTradeNamesCount,
    historyCount,
    regActionsCount,
    regulatorsCount,
    agentsCount,
  ] = await Promise.all([
    pool.query("SELECT COUNT(*)::int AS count FROM company_names WHERE company_id = $1", [companyId]),
    pool.query(
      `SELECT nmls_license_record_id, regulator_id, resident_agent_id, renewed_through
       FROM company_licenses
       WHERE company_id = $1
       ORDER BY nmls_license_record_id`,
      [companyId]
    ),
    pool.query(
      `SELECT COUNT(*)::int AS count
       FROM company_license_trade_names cltn
       JOIN company_licenses cl ON cl.id = cltn.company_license_id
       WHERE cl.company_id = $1`,
      [companyId]
    ),
    pool.query(
      `SELECT COUNT(*)::int AS count
       FROM company_license_status_history clsh
       JOIN company_licenses cl ON cl.id = clsh.company_license_id
       WHERE cl.company_id = $1`,
      [companyId]
    ),
    pool.query(
      "SELECT COUNT(*)::int AS count FROM company_regulatory_actions WHERE company_id = $1",
      [companyId]
    ),
    pool.query("SELECT COUNT(*)::int AS count FROM regulators WHERE name = $1", [
      testRegulatorName,
    ]),
    pool.query(
      "SELECT COUNT(*)::int AS count FROM resident_agents WHERE address = $1",
      [testAgentAddress]
    ),
  ]);

  assert.equal(namesCount.rows[0].count, 3);
  assert.equal(licensesRows.rows.length, 2);
  assert.equal(licensesRows.rows[0].renewed_through, 2027);
  assert.equal(licensesRows.rows[0].regulator_id, regulatorId);
  assert.equal(licensesRows.rows[1].regulator_id, regulatorId);
  assert.equal(licensesRows.rows[0].resident_agent_id, residentAgentId);
  assert.equal(licensesRows.rows[1].resident_agent_id, residentAgentId);
  assert.equal(licenseTradeNamesCount.rows[0].count, 3);
  assert.equal(historyCount.rows[0].count, 3);
  assert.equal(regActionsCount.rows[0].count, 2);
  assert.equal(regulatorsCount.rows[0].count, 1);
  assert.equal(agentsCount.rows[0].count, 1);

  await assert.rejects(
    pool.query(
      "INSERT INTO company_names (company_id, name_type, name) VALUES ($1, 'INVALID_TYPE', 'Bad')",
      [companyId]
    ),
    (error) => error.code === "23514"
  );

  await assert.rejects(
    pool.query(
      `INSERT INTO company_license_status_history (
         company_license_id, start_date, end_date, authorized_to_conduct_business
       ) VALUES ($1, DATE '2025-05-01', DATE '2024-05-01', TRUE)`,
      [firstRun.activeLicId]
    ),
    (error) => error.code === "23514"
  );

  const indResult = await pool.query(
    `INSERT INTO individuals (nmls_id, first_name, last_name)
     VALUES ($1, 'Jane', 'Originator')
     RETURNING id`,
    [testIndividualNmlsId]
  );
  individualId = indResult.rows[0].id;

  await pool.query(
    `INSERT INTO employment_relationships (
       company_id, individual_id, authorization_status, is_active, start_date
     ) VALUES ($1, $2, 'Authorized', TRUE, DATE '2024-01-15')`,
    [companyId, individualId]
  );

  const joinResult = await pool.query(
    `SELECT c.nmls_id AS company_nmls_id, i.nmls_id AS individual_nmls_id, er.is_active
     FROM employment_relationships er
     JOIN companies c ON c.id = er.company_id
     JOIN individuals i ON i.id = er.individual_id
     WHERE c.id = $1 AND i.id = $2`,
    [companyId, individualId]
  );
  assert.deepEqual(joinResult.rows, [
    {
      company_nmls_id: testCompanyNmlsId,
      individual_nmls_id: testIndividualNmlsId,
      is_active: true,
    },
  ]);
});
