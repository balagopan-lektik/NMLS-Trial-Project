import copy
import os
import re
import unittest
from datetime import date
from unittest.mock import patch

import persist_entity
from persist_entity import (
    DatabaseConfigError,
    PersistenceError,
    REQUIRED_SCHEMA,
    SchemaCompatibilityError,
    _load_database_url,
    _redact_error,
    check_schema_compatibility,
    format_save_summary,
    persist_entity as save_entity,
)


def _norm_sql(sql: str) -> str:
    return " ".join(sql.split())


def _coalesce(new, old):
    return old if new is None else new


def _full_schema_rows() -> list[tuple[str, str]]:
    return [
        (table, col)
        for table, cols in REQUIRED_SCHEMA.items()
        for col in cols
    ]


class FakeTransaction:
    def __init__(self, conn: "FakeConnection"):
        self.conn = conn
        self._snapshot = None

    def __enter__(self):
        self._snapshot = copy.deepcopy(self.conn.tables)
        self._next_ids = copy.deepcopy(self.conn.next_ids)
        self.conn.transactions_started += 1
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self.conn.tables = self._snapshot
            self.conn.next_ids = self._next_ids
            self.conn.rollbacks += 1
        else:
            self.conn.commits += 1
        return False


class FakeCursor:
    def __init__(self, conn: "FakeConnection"):
        self.conn = conn
        self._rows: list[tuple] = []
        self._idx = 0

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False

    def execute(self, sql: str, params=None):
        norm = _norm_sql(sql)
        params = tuple(params or ())
        self.conn.executed.append((norm, params))
        self._rows = []
        self._idx = 0

        if self.conn.fail_on and self.conn.fail_on in norm:
            raise self.conn.fail_exc

        if "FROM information_schema.columns" in norm:
            self._rows = list(self.conn.schema_rows)
            return

        if norm.startswith("INSERT INTO individuals ("):
            cols = (
                "nmls_id", "first_name", "middle_name", "last_name",
                "other_names", "prior_other_names", "prior_legal_names", "phone", "fax",
            )
            incoming = dict(zip(cols, params))
            existing = self.conn.find_one("individuals", nmls_id=incoming["nmls_id"])
            if existing is None:
                row_id = self.conn.insert("individuals", incoming)
                self._rows = [(row_id, True)]
            else:
                changed = False
                for col in cols[1:]:
                    merged = _coalesce(incoming[col], existing[col])
                    if merged != existing[col]:
                        existing[col] = merged
                        changed = True
                if changed:
                    self._rows = [(existing["id"], False)]
            return

        if norm.startswith("SELECT id FROM individuals WHERE nmls_id = %s"):
            row = self.conn.find_one("individuals", nmls_id=params[0])
            self._rows = [(row["id"],)] if row else []
            return

        if norm.startswith("SELECT id FROM individual_names"):
            ind_id, name_type, name = params
            matches = self.conn.find_all(
                "individual_names", individual_id=ind_id, name_type=name_type, name=name
            )
            self._rows = [(m["id"],) for m in matches]
            return

        if norm.startswith("INSERT INTO individual_names"):
            ind_id, name, name_type = params
            self.conn.insert(
                "individual_names",
                {"individual_id": ind_id, "name": name, "name_type": name_type},
            )
            return

        if norm.startswith("SELECT id, license_type, license_status, license_number"):
            if "AND license_number = %s" in norm:
                ind_id, reg, lic_num = params
                matches = self.conn.find_all(
                    "individual_licenses",
                    individual_id=ind_id,
                    regulator_name=reg,
                    license_number=lic_num,
                )
            else:
                ind_id, reg, lic_type, orig_date = params
                matches = self.conn.find_all(
                    "individual_licenses",
                    individual_id=ind_id,
                    regulator_name=reg,
                    license_type=lic_type,
                    original_issue_date=orig_date,
                )
            self._rows = [
                (
                    m["id"],
                    m["license_type"],
                    m["license_status"],
                    m["license_number"],
                    m["issue_date"],
                    m["original_issue_date"],
                    m["expiration_date"],
                    m["authorized_to_conduct_business"],
                    m["status_date"],
                    m["renewed_through"],
                    m["regulator_url"],
                    m["complaint_url"],
                )
                for m in matches
            ]
            return

        if norm.startswith("INSERT INTO individual_licenses"):
            cols = (
                "individual_id", "regulator_name", "license_type", "license_status",
                "license_number", "issue_date", "original_issue_date", "expiration_date",
                "authorized_to_conduct_business", "status_date",
                "renewed_through", "regulator_url", "complaint_url",
            )
            row_id = self.conn.insert("individual_licenses", dict(zip(cols, params)))
            self._rows = [(row_id,)]
            return

        if norm.startswith("UPDATE individual_licenses"):
            (
                lic_type, lic_status, lic_num, issue_date, orig_date, exp_date,
                authorized, status_date, renewed_through, regulator_url, complaint_url,
                row_id,
            ) = params
            row = self.conn.find_one("individual_licenses", id=row_id)
            row["license_type"] = _coalesce(lic_type, row["license_type"])
            row["license_status"] = _coalesce(lic_status, row["license_status"])
            row["license_number"] = _coalesce(lic_num, row["license_number"])
            row["issue_date"] = _coalesce(issue_date, row["issue_date"])
            row["original_issue_date"] = _coalesce(orig_date, row["original_issue_date"])
            row["expiration_date"] = _coalesce(exp_date, row["expiration_date"])
            row["authorized_to_conduct_business"] = _coalesce(authorized, row["authorized_to_conduct_business"])
            row["status_date"] = _coalesce(status_date, row["status_date"])
            row["renewed_through"] = _coalesce(renewed_through, row["renewed_through"])
            row["regulator_url"] = _coalesce(regulator_url, row["regulator_url"])
            row["complaint_url"] = _coalesce(complaint_url, row["complaint_url"])
            return

        if norm.startswith("INSERT INTO individual_license_status_history"):
            (
                license_id, agency, start_date, end_date,
                end_status_label, authorized, temp_auth_date,
            ) = params
            auth_key = 1 if authorized is True else (0 if authorized is False else -1)
            key = (license_id, agency or "", start_date or date(1, 1, 1), auth_key)
            existing = next(
                (
                    r
                    for r in self.conn.tables["individual_license_status_history"]
                    if (
                        r["individual_license_id"],
                        r["agency"] or "",
                        r["start_date"] or date(1, 1, 1),
                        1 if r["authorized_to_conduct_business"] is True else (
                            0 if r["authorized_to_conduct_business"] is False else -1
                        ),
                    )
                    == key
                ),
                None,
            )
            if existing is None:
                row_id = self.conn.insert(
                    "individual_license_status_history",
                    {
                        "individual_license_id": license_id,
                        "agency": agency,
                        "start_date": start_date,
                        "end_date": end_date,
                        "end_status_label": end_status_label,
                        "authorized_to_conduct_business": authorized,
                        "temporary_authority_begin_date": temp_auth_date,
                    },
                )
                self._rows = [(row_id, True)]
            else:
                changed = False
                for col, val in (
                    ("end_date", end_date),
                    ("end_status_label", end_status_label),
                    ("temporary_authority_begin_date", temp_auth_date),
                ):
                    merged = _coalesce(val, existing[col])
                    if merged != existing[col]:
                        existing[col] = merged
                        changed = True
                if changed:
                    self._rows = [(existing["id"], False)]
            return

        if norm.startswith("INSERT INTO individual_office_locations"):
            cols = (
                "individual_id", "company_name", "company_nmls_id",
                "street_address", "city_state_zip", "phone",
            )
            incoming = dict(zip(cols, params))
            key = (
                incoming["individual_id"],
                incoming["company_name"] or "",
                incoming["company_nmls_id"] or "",
                incoming["street_address"] or "",
                incoming["city_state_zip"] or "",
                incoming["phone"] or "",
            )
            existing = next(
                (
                    r
                    for r in self.conn.tables["individual_office_locations"]
                    if (
                        r["individual_id"],
                        r["company_name"] or "",
                        r["company_nmls_id"] or "",
                        r["street_address"] or "",
                        r["city_state_zip"] or "",
                        r["phone"] or "",
                    )
                    == key
                ),
                None,
            )
            if existing is None:
                row_id = self.conn.insert("individual_office_locations", incoming)
                self._rows = [(row_id,)]
            return

        if norm.startswith("SELECT id, source_url FROM individual_regulatory_actions"):
            ind_id, source, auth, action_type, issue_date, summary_text = params
            matches = self.conn.find_all(
                "individual_regulatory_actions",
                individual_id=ind_id,
                action_source=source,
                authority_type=auth,
                action_type=action_type,
                issue_date=issue_date,
                summary=summary_text,
            )
            self._rows = [(m["id"], m["source_url"]) for m in matches]
            return

        if norm.startswith("INSERT INTO individual_regulatory_actions"):
            cols = (
                "individual_id", "action_source", "authority_type", "action_type",
                "issue_date", "summary", "source_url",
            )
            self.conn.insert("individual_regulatory_actions", dict(zip(cols, params)))
            return

        if norm.startswith("UPDATE individual_regulatory_actions"):
            source_url, row_id = params
            row = self.conn.find_one("individual_regulatory_actions", id=row_id)
            row["source_url"] = _coalesce(source_url, row["source_url"])
            return

        if norm.startswith("INSERT INTO companies (nmls_id, legal_name)"):
            nmls_id, legal_name = params
            existing = self.conn.find_one("companies", nmls_id=nmls_id)
            if existing is None:
                row = {col: None for col in REQUIRED_SCHEMA["companies"] if col != "id"}
                row["nmls_id"] = nmls_id
                row["legal_name"] = legal_name
                row_id = self.conn.insert("companies", row)
                self._rows = [(row_id,)]
            return

        if norm.startswith("INSERT INTO companies ("):
            cols = (
                "nmls_id", "legal_name", "trade_name", "phone", "fax", "website",
                "street_address", "mailing_address", "toll_free_number", "email",
                "sponsored_mlos", "fiscal_year_end", "formed_in", "date_formed",
                "stock_symbol", "business_structure", "has_regulatory_actions",
                "active_branch_count", "inactive_branch_count", "branches_url",
            )
            incoming = dict(zip(cols, params))
            existing = self.conn.find_one("companies", nmls_id=incoming["nmls_id"])
            if existing is None:
                row_id = self.conn.insert("companies", incoming)
                self._rows = [(row_id, True)]
            else:
                changed = False
                for col in cols[1:]:
                    merged = _coalesce(incoming[col], existing[col])
                    if merged != existing[col]:
                        existing[col] = merged
                        changed = True
                if changed:
                    self._rows = [(existing["id"], False)]
            return

        if norm.startswith("SELECT id FROM companies WHERE nmls_id = %s"):
            row = self.conn.find_one("companies", nmls_id=params[0])
            self._rows = [(row["id"],)] if row else []
            return

        if norm.startswith("SELECT id, authorization_status, is_active FROM employment_relationships"):
            company_id, individual_id, start_date, end_date = params
            matches = self.conn.find_all(
                "employment_relationships",
                company_id=company_id,
                individual_id=individual_id,
                start_date=start_date,
                end_date=end_date,
            )
            self._rows = [(m["id"], m["authorization_status"], m["is_active"]) for m in matches]
            return

        if norm.startswith("INSERT INTO employment_relationships"):
            cols = (
                "company_id", "individual_id", "authorization_status",
                "is_active", "start_date", "end_date",
            )
            self.conn.insert("employment_relationships", dict(zip(cols, params)))
            return

        if norm.startswith("UPDATE employment_relationships"):
            auth_status, is_active, row_id = params
            row = self.conn.find_one("employment_relationships", id=row_id)
            row["authorization_status"] = _coalesce(auth_status, row["authorization_status"])
            row["is_active"] = _coalesce(is_active, row["is_active"])
            return

        if norm.startswith("INSERT INTO company_names"):
            company_id, name, name_type = params
            existing = self.conn.find_one(
                "company_names", company_id=company_id, name_type=name_type, name=name
            )
            if existing is None:
                row_id = self.conn.insert(
                    "company_names",
                    {"company_id": company_id, "name": name, "name_type": name_type},
                )
                self._rows = [(row_id,)]
            return

        if norm.startswith("INSERT INTO regulators"):
            name, home_url, complaint_url = params
            existing = self.conn.find_one("regulators", name=name)
            if existing is None:
                row_id = self.conn.insert(
                    "regulators",
                    {"name": name, "home_url": home_url, "complaint_url": complaint_url},
                )
                self._rows = [(row_id, True)]
            else:
                changed = False
                for col, val in (("home_url", home_url), ("complaint_url", complaint_url)):
                    merged = _coalesce(val, existing[col])
                    if merged != existing[col]:
                        existing[col] = merged
                        changed = True
                if changed:
                    self._rows = [(existing["id"], False)]
            return

        if norm.startswith("SELECT id FROM regulators WHERE name = %s"):
            row = self.conn.find_one("regulators", name=params[0])
            self._rows = [(row["id"],)] if row else []
            return

        if norm.startswith("INSERT INTO resident_agents"):
            cols = ("company_name", "agent_name", "title", "address", "phone", "fax")
            incoming = dict(zip(cols, params))
            key = tuple(incoming[c] or "" for c in cols)
            existing = next(
                (r for r in self.conn.tables["resident_agents"] if tuple(r[c] or "" for c in cols) == key),
                None,
            )
            if existing is None:
                row_id = self.conn.insert("resident_agents", incoming)
                self._rows = [(row_id,)]
            return

        if norm.startswith("SELECT id FROM resident_agents"):
            cols = ("company_name", "agent_name", "title", "address", "phone", "fax")
            key = tuple(v or "" for v in params)
            existing = next(
                (r for r in self.conn.tables["resident_agents"] if tuple(r[c] or "" for c in cols) == key),
                None,
            )
            self._rows = [(existing["id"],)] if existing else []
            return

        if norm.startswith("INSERT INTO company_licenses"):
            cols = (
                "company_id", "nmls_license_record_id", "regulator_id", "resident_agent_id",
                "license_name", "license_number", "authorized_to_conduct_business", "is_active",
                "original_issue_date", "license_status", "status_date", "renewed_through",
            )
            incoming = dict(zip(cols, params))
            existing = self.conn.find_one(
                "company_licenses", nmls_license_record_id=incoming["nmls_license_record_id"]
            )
            if existing is None:
                row_id = self.conn.insert("company_licenses", incoming)
                self._rows = [(row_id, True)]
            else:
                changed = False
                for col in cols:
                    if col == "nmls_license_record_id":
                        continue
                    merged = _coalesce(incoming[col], existing[col])
                    if merged != existing[col]:
                        existing[col] = merged
                        changed = True
                if changed:
                    self._rows = [(existing["id"], False)]
            return

        if norm.startswith("SELECT id FROM company_licenses WHERE nmls_license_record_id = %s"):
            row = self.conn.find_one("company_licenses", nmls_license_record_id=params[0])
            self._rows = [(row["id"],)] if row else []
            return

        if norm.startswith("INSERT INTO company_license_trade_names"):
            license_id, trade_name = params
            existing = self.conn.find_one(
                "company_license_trade_names",
                company_license_id=license_id,
                trade_name=trade_name,
            )
            if existing is None:
                row_id = self.conn.insert(
                    "company_license_trade_names",
                    {"company_license_id": license_id, "trade_name": trade_name},
                )
                self._rows = [(row_id,)]
            return

        if norm.startswith("INSERT INTO company_license_status_history"):
            license_id, start_date, end_date, end_status_label, authorized = params
            existing = self.conn.find_one(
                "company_license_status_history",
                company_license_id=license_id,
                start_date=start_date,
                authorized_to_conduct_business=authorized,
            )
            if existing is None:
                row_id = self.conn.insert(
                    "company_license_status_history",
                    {
                        "company_license_id": license_id,
                        "start_date": start_date,
                        "end_date": end_date,
                        "end_status_label": end_status_label,
                        "authorized_to_conduct_business": authorized,
                    },
                )
                self._rows = [(row_id, True)]
            else:
                changed = False
                for col, val in (("end_date", end_date), ("end_status_label", end_status_label)):
                    merged = _coalesce(val, existing[col])
                    if merged != existing[col]:
                        existing[col] = merged
                        changed = True
                if changed:
                    self._rows = [(existing["id"], False)]
            return

        if norm.startswith("INSERT INTO company_regulatory_actions"):
            cols = (
                "company_id", "regulator_name", "regulator_url", "action_type",
                "action_date", "multi_state_action_id", "docket_number",
                "document_title", "document_url",
            )
            incoming = dict(zip(cols, params))
            key = (
                incoming["company_id"],
                incoming["regulator_name"],
                incoming["action_type"],
                incoming["action_date"] or date(1, 1, 1),
                incoming["docket_number"] or "",
            )
            existing = next(
                (
                    r
                    for r in self.conn.tables["company_regulatory_actions"]
                    if (
                        r["company_id"],
                        r["regulator_name"],
                        r["action_type"],
                        r["action_date"] or date(1, 1, 1),
                        r["docket_number"] or "",
                    )
                    == key
                ),
                None,
            )
            if existing is None:
                row_id = self.conn.insert("company_regulatory_actions", incoming)
                self._rows = [(row_id, True)]
            else:
                changed = False
                for col in ("regulator_url", "multi_state_action_id", "document_title", "document_url"):
                    merged = _coalesce(incoming[col], existing[col])
                    if merged != existing[col]:
                        existing[col] = merged
                        changed = True
                if changed:
                    self._rows = [(existing["id"], False)]
            return

        raise AssertionError(f"Unhandled SQL in FakeCursor: {norm}")

    def fetchone(self):
        if self._idx >= len(self._rows):
            return None
        row = self._rows[self._idx]
        self._idx += 1
        return row

    def fetchall(self):
        rows = self._rows[self._idx :]
        self._idx = len(self._rows)
        return rows


class FakeConnection:
    def __init__(self, schema_rows=None):
        self.schema_rows = _full_schema_rows() if schema_rows is None else list(schema_rows)
        self.tables: dict[str, list[dict]] = {table: [] for table in REQUIRED_SCHEMA}
        self.next_ids: dict[str, int] = {table: 1 for table in REQUIRED_SCHEMA}
        self.executed: list[tuple[str, tuple]] = []
        self.transactions_started = 0
        self.commits = 0
        self.rollbacks = 0
        self.fail_on: str | None = None
        self.fail_exc: BaseException = RuntimeError("boom")

    def cursor(self):
        return FakeCursor(self)

    def transaction(self):
        return FakeTransaction(self)

    def insert(self, table: str, row: dict) -> int:
        row_id = self.next_ids[table]
        self.next_ids[table] += 1
        stored = dict(row)
        stored["id"] = row_id
        self.tables[table].append(stored)
        return row_id

    def find_all(self, table: str, **criteria) -> list[dict]:
        return [
            row
            for row in self.tables[table]
            if all(row.get(k) == v for k, v in criteria.items())
        ]

    def find_one(self, table: str, **criteria) -> dict | None:
        matches = self.find_all(table, **criteria)
        return matches[0] if matches else None


def _sample_individual() -> dict:
    return {
        "entity_type": "INDIVIDUAL",
        "nmls_id": "102286",
        "individual": {
            "nmls_id": "102286",
            "first_name": "Jane",
            "middle_name": "A",
            "last_name": "Doe",
            "display_name": "Jane A Doe",
            "phone": "555-0100",
            "fax": "555-0101",
            "other_names": "J. Doe",
            "prior_other_names": None,
            "prior_legal_names": "Jane Smith",
            "has_regulatory_actions": True,
        },
        "names": [
            {"name": "Jane A Doe", "name_type": "LEGAL"},
            {"name": "J. Doe", "name_type": "OTHER"},
            {"name": "Jane Smith", "name_type": "PRIOR_LEGAL"},
        ],
        "federal_registrations": [
            {
                "regulator_name": None,
                "license_type": "Federal Registration",
                "license_status": "Active",
                "license_number": None,
                "issue_date": "2020-01-01",
                "original_issue_date": "2020-01-01",
                "expiration_date": None,
                "authorized_to_conduct_business": True,
                "status_date": "2020-01-01",
                "renewed_through": "2026",
                "regulator_url": None,
                "complaint_url": None,
                "status_history": [
                    {
                        "agency": "CFPB",
                        "start_date": "2020-01-01",
                        "end_date": None,
                        "end_status_label": "Present",
                        "authorized_to_conduct_business": True,
                        "temporary_authority_begin_date": None,
                    }
                ],
            }
        ],
        "state_licenses": [
            {
                "regulator_name": "California DFPI",
                "license_type": "Mortgage Loan Originator",
                "license_status": "Approved",
                "license_number": "CA-12345",
                "issue_date": "2021-03-01",
                "original_issue_date": "2019-06-15",
                "expiration_date": "2026-12-31",
                "authorized_to_conduct_business": True,
                "status_date": "2024-02-01",
                "renewed_through": "2026",
                "regulator_url": "https://dfpi.ca.gov",
                "complaint_url": "https://dfpi.ca.gov/complaint",
                "status_history": [
                    {
                        "agency": "California DFPI",
                        "start_date": "2019-06-15",
                        "end_date": None,
                        "end_status_label": "Present",
                        "authorized_to_conduct_business": True,
                        "temporary_authority_begin_date": "2019-05-01",
                    }
                ],
            }
        ],
        "employment_relationships": [
            {
                "company_nmls_id": "9999",
                "company_legal_name": "Acme Lending LLC",
                "authorization_status": "Authorized",
                "is_active": True,
                "start_date": "2021-01-10",
                "end_date": None,
            }
        ],
        "office_locations": [
            {
                "company_name": "Acme Lending LLC",
                "company_nmls_id": "9999",
                "street_address": "1 Main St",
                "city_state_zip": "Los Angeles, CA 90001",
                "phone": "555-0200",
            }
        ],
        "regulatory_actions": [
            {
                "action_source": "STATE",
                "authority_type": "California DFPI",
                "action_type": "Order",
                "issue_date": "2022-05-01",
                "summary": "Consent order",
                "source_url": "https://example.org/order/1",
            }
        ],
        "warnings": [],
    }


def _sample_company() -> dict:
    return {
        "entity_type": "COMPANY",
        "nmls_id": "3030",
        "company": {
            "nmls_id": "3030",
            "legal_name": "Example Mortgage Corp",
            "trade_name": "Example Home Loans",
            "phone": "800-555-0199",
            "fax": "800-555-0198",
            "website": "https://example-mortgage.test",
            "street_address": "100 Center Ave",
            "mailing_address": "PO Box 100",
            "toll_free_number": "888-555-0100",
            "email": "compliance@example-mortgage.test",
            "sponsored_mlos": 42,
            "fiscal_year_end": "December",
            "formed_in": "Delaware",
            "date_formed": "2005-04-12",
            "stock_symbol": "EXMP",
            "business_structure": "Corporation",
            "has_regulatory_actions": True,
            "active_branch_count": 5,
            "inactive_branch_count": 2,
            "branches_url": "https://www.nmlsconsumeraccess.org/EntityDetails.aspx/branches/3030",
        },
        "names": [
            {"name": "Example Home Loans", "name_type": "OTHER_TRADE"},
            {"name": "Old Example DBA", "name_type": "PRIOR_OTHER_TRADE"},
            {"name": "Example Funding Inc", "name_type": "PRIOR_LEGAL"},
        ],
        "licenses": [
            {
                "nmls_license_record_id": 77001,
                "license_name": "Residential Mortgage Lender",
                "license_number": "ML-77001",
                "authorized_to_conduct_business": True,
                "is_active": True,
                "original_issue_date": "2010-02-01",
                "license_status": "Approved",
                "status_date": "2024-01-15",
                "renewed_through": 2026,
                "regulator": {
                    "name": "New York DFS",
                    "home_url": "https://www.dfs.ny.gov",
                    "complaint_url": "https://www.dfs.ny.gov/complaint",
                },
                "resident_agent": {
                    "company_name": "Registered Agents Inc",
                    "agent_name": "Sam Agent",
                    "title": "Manager",
                    "address": "10 State St, Albany, NY",
                    "phone": "518-555-0100",
                    "fax": None,
                },
                "trade_names": ["Example NY Loans", "Example Direct"],
                "status_history": [
                    {
                        "start_date": "2010-02-01",
                        "end_date": "2020-12-31",
                        "end_status_label": None,
                        "authorized_to_conduct_business": True,
                    },
                    {
                        "start_date": "2021-01-01",
                        "end_date": None,
                        "end_status_label": "Present",
                        "authorized_to_conduct_business": True,
                    },
                ],
            }
        ],
        "regulatory_actions": [
            {
                "regulator_name": "New York DFS",
                "regulator_url": "https://www.dfs.ny.gov",
                "action_type": "Fine",
                "action_date": "2023-08-20",
                "multi_state_action_id": "MS-99",
                "docket_number": "DK-2023-1",
                "document_title": "Settlement Order",
                "document_url": "https://www.dfs.ny.gov/orders/dk-2023-1",
            }
        ],
        "warnings": [],
    }


class ConfigAndSchemaTests(unittest.TestCase):
    def test_missing_database_url_raises_config_error(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch.object(persist_entity, "load_dotenv"):
                with self.assertRaises(DatabaseConfigError):
                    _load_database_url()

    def test_blank_explicit_database_url_raises_config_error(self):
        with self.assertRaises(DatabaseConfigError):
            _load_database_url("   ")

    def test_env_database_url_uses_dotenv_when_unset(self):
        def fake_load_dotenv():
            os.environ["DATABASE_URL"] = "postgresql://user:pass@localhost:5432/nmls"

        with patch.dict(os.environ, {}, clear=True):
            with patch.object(persist_entity, "load_dotenv", side_effect=fake_load_dotenv) as loader:
                url = _load_database_url()
        loader.assert_called_once()
        self.assertEqual(url, "postgresql://user:pass@localhost:5432/nmls")

    def test_redact_error_scrubs_uri_encoded_and_conninfo_passwords(self):
        raw_url = "postgresql://appuser:s3cr3t%21%40pw@db.internal:5432/appdb"
        err = RuntimeError(
            f"connection failed for {raw_url}: password s3cr3t!@pw and s3cr3t%21%40pw rejected"
        )
        redacted = _redact_error(err, raw_url)
        self.assertNotIn("s3cr3t", redacted)
        self.assertNotIn(raw_url, redacted)
        self.assertIn("[REDACTED", redacted)

        conninfo = "host=db.internal dbname=app user=app password='top secret!'"
        redacted_ci = _redact_error(f"failed: {conninfo} (top secret!)", conninfo)
        self.assertNotIn("top secret!", redacted_ci)
        self.assertIn("[REDACTED]", redacted_ci)

        standalone_err = _redact_error("bad url postgres://u:hiddenpass@localhost/db")
        self.assertNotIn("hiddenpass", standalone_err)
        self.assertIn("[REDACTED]", standalone_err)

    def test_schema_compatibility_passes_when_all_tables_and_columns_present(self):
        conn = FakeConnection()
        check_schema_compatibility(conn)
        self.assertEqual(len(conn.executed), 1)
        self.assertIn("information_schema.columns", conn.executed[0][0])

    def test_schema_compatibility_reports_missing_table_and_column_without_writes(self):
        rows = [
            (table, col)
            for table, col in _full_schema_rows()
            if table != "company_license_trade_names"
            and not (table == "companies" and col == "branches_url")
        ]
        conn = FakeConnection(schema_rows=rows)
        with self.assertRaises(SchemaCompatibilityError) as ctx:
            save_entity(_sample_company(), connection=conn)

        message = str(ctx.exception)
        self.assertIn("company_license_trade_names", message)
        self.assertIn("companies.branches_url", message)
        self.assertEqual(conn.transactions_started, 0)
        self.assertEqual(len(conn.executed), 1)

    def test_expanded_schema_compatibility_reports_missing_new_objects(self):
        rows = [
            (table, col)
            for table, col in _full_schema_rows()
            if table not in ("individual_license_status_history", "individual_office_locations")
            and not (table == "individual_licenses" and col == "regulator_url")
        ]
        conn = FakeConnection(schema_rows=rows)
        with self.assertRaises(SchemaCompatibilityError) as ctx:
            save_entity(_sample_individual(), connection=conn)

        message = str(ctx.exception)
        self.assertIn("individual_license_status_history", message)
        self.assertIn("individual_office_locations", message)
        self.assertIn("individual_licenses.regulator_url", message)
        self.assertEqual(conn.transactions_started, 0)
        self.assertEqual(len(conn.executed), 1)

    def test_format_save_summary_renders_counts_and_warnings(self):
        text = format_save_summary({
            "entity_type": "INDIVIDUAL",
            "nmls_id": "102286",
            "status": "saved",
            "inserted": {"individuals": 1},
            "updated": {},
            "unchanged": {"individual_names": 2},
            "skipped": {"office_locations": 1},
            "warnings": ["office_locations unsupported"],
        })
        self.assertIn("INDIVIDUAL 102286", text)
        self.assertIn("individuals=1", text)
        self.assertIn("individual_names=2", text)
        self.assertIn("office_locations=1", text)
        self.assertIn("office_locations unsupported", text)


class IndividualPersistenceTests(unittest.TestCase):
    def test_individual_insert_and_idempotent_repeat(self):
        conn = FakeConnection()
        record = _sample_individual()

        first = save_entity(record, connection=conn)
        self.assertEqual(first["inserted"]["individuals"], 1)
        self.assertEqual(first["inserted"]["individual_names"], 3)
        self.assertEqual(first["inserted"]["individual_licenses"], 2)  # federal reg (NULL regulator) + state license
        self.assertEqual(first["inserted"]["individual_license_status_history"], 2)
        self.assertEqual(first["inserted"]["individual_office_locations"], 1)
        self.assertNotIn("individual_licenses", first["skipped"])
        self.assertEqual(first["inserted"]["individual_regulatory_actions"], 1)
        self.assertEqual(first["inserted"]["companies"], 1)  # minimal stub
        self.assertEqual(first["inserted"]["employment_relationships"], 1)
        self.assertNotIn("office_locations", first["skipped"])
        self.assertFalse(any("office_locations" in w for w in first["warnings"]))
        self.assertFalse(any("regulator_name" in w for w in first["warnings"]))
        self.assertEqual(conn.commits, 1)

        # Ensure NULL-safe matching for regulator_name on individual_licenses.
        lic_selects = [sql for sql, _ in conn.executed if "FROM individual_licenses" in sql]
        self.assertTrue(lic_selects)
        for sql in lic_selects:
            self.assertIn("regulator_name IS NOT DISTINCT FROM %s", sql)

        # Parser-only fields are never referenced in the individuals SQL.
        ind_sql = next(sql for sql, _ in conn.executed if sql.startswith("INSERT INTO individuals"))
        self.assertNotIn("display_name", ind_sql)
        self.assertNotIn("has_regulatory_actions", ind_sql)

        all_sql = "\n".join(sql for sql, _ in conn.executed)
        self.assertIn("WHEN authorized_to_conduct_business IS TRUE THEN 1", all_sql)
        self.assertIn("INSERT INTO individual_office_locations", all_sql)

        second = save_entity(record, connection=conn)
        self.assertEqual(second["inserted"], {})
        self.assertEqual(second["updated"], {})
        self.assertEqual(second["unchanged"]["individuals"], 1)
        self.assertEqual(second["unchanged"]["individual_names"], 3)
        self.assertEqual(second["unchanged"]["individual_licenses"], 2)
        self.assertEqual(second["unchanged"]["individual_license_status_history"], 2)
        self.assertEqual(second["unchanged"]["individual_office_locations"], 1)
        self.assertEqual(second["unchanged"]["individual_regulatory_actions"], 1)
        self.assertEqual(second["unchanged"]["employment_relationships"], 1)
        self.assertEqual(len(conn.tables["individuals"]), 1)
        self.assertEqual(len(conn.tables["individual_names"]), 3)
        self.assertEqual(len(conn.tables["individual_licenses"]), 2)
        self.assertEqual(len(conn.tables["individual_license_status_history"]), 2)
        self.assertEqual(len(conn.tables["individual_office_locations"]), 1)
        self.assertEqual(len(conn.tables["individual_regulatory_actions"]), 1)
        self.assertEqual(len(conn.tables["employment_relationships"]), 1)
        self.assertEqual(len(conn.tables["companies"]), 1)

    def test_individual_omitted_fields_preserve_existing_values_and_child_rows(self):
        conn = FakeConnection()
        save_entity(_sample_individual(), connection=conn)

        later = {
            "entity_type": "INDIVIDUAL",
            "nmls_id": "102286",
            "individual": {
                "nmls_id": "102286",
                "first_name": "Jane",
                "middle_name": None,
                "last_name": "Doe",
                "phone": None,
                "fax": "555-9999",
            },
            "names": [],
            "federal_registrations": [],
            "state_licenses": [
                {
                    "regulator_name": "California DFPI",
                    "license_type": None,
                    "license_status": "Renewed",
                    "license_number": "CA-12345",
                    "issue_date": None,
                    "original_issue_date": None,
                    "expiration_date": None,
                    "authorized_to_conduct_business": None,
                    "status_date": None,
                    "renewed_through": None,
                    "regulator_url": None,
                    "complaint_url": None,
                    "status_history": [
                        {
                            "agency": "California DFPI",
                            "start_date": "2019-06-15",
                            "end_date": "2026-12-31",
                            "end_status_label": None,
                            "authorized_to_conduct_business": True,
                            "temporary_authority_begin_date": None,
                        }
                    ],
                }
            ],
            "employment_relationships": [],
            "office_locations": [],
            "regulatory_actions": [],
        }
        summary = save_entity(later, connection=conn)
        self.assertEqual(summary["updated"]["individuals"], 1)
        self.assertEqual(summary["updated"]["individual_licenses"], 1)
        self.assertEqual(summary["updated"]["individual_license_status_history"], 1)

        ind = conn.tables["individuals"][0]
        self.assertEqual(ind["middle_name"], "A")
        self.assertEqual(ind["phone"], "555-0100")
        self.assertEqual(ind["fax"], "555-9999")

        lic = next(r for r in conn.tables["individual_licenses"] if r["regulator_name"] == "California DFPI")
        self.assertEqual(lic["license_type"], "Mortgage Loan Originator")
        self.assertEqual(lic["license_status"], "Renewed")
        self.assertEqual(lic["expiration_date"], date(2026, 12, 31))
        self.assertIs(lic["authorized_to_conduct_business"], True)
        self.assertEqual(lic["status_date"], date(2024, 2, 1))
        self.assertEqual(lic["renewed_through"], "2026")
        self.assertEqual(lic["regulator_url"], "https://dfpi.ca.gov")
        self.assertEqual(lic["complaint_url"], "https://dfpi.ca.gov/complaint")

        hist = next(
            r for r in conn.tables["individual_license_status_history"]
            if r["agency"] == "California DFPI"
        )
        self.assertEqual(hist["end_date"], date(2026, 12, 31))
        self.assertEqual(hist["end_status_label"], "Present")
        self.assertEqual(hist["temporary_authority_begin_date"], date(2019, 5, 1))

        # Absent child rows from earlier scrape are retained.
        self.assertEqual(len(conn.tables["individual_names"]), 3)
        self.assertEqual(len(conn.tables["individual_office_locations"]), 1)
        self.assertEqual(len(conn.tables["employment_relationships"]), 1)
        self.assertEqual(len(conn.tables["individual_regulatory_actions"]), 1)

    def test_individual_invalid_rows_and_employment_company_rules(self):
        conn = FakeConnection()
        conn.insert(
            "companies",
            {
                **{col: None for col in REQUIRED_SCHEMA["companies"] if col != "id"},
                "nmls_id": "5555",
                "legal_name": "Existing Corp",
                "phone": "800-111-2222",
            },
        )
        record = {
            "entity_type": "INDIVIDUAL",
            "nmls_id": "200001",
            "individual": {"nmls_id": "200001", "first_name": "Bob", "last_name": "Smith"},
            "names": [
                {"name": "Bad Type", "name_type": "OTHER_TRADE"},
                {"name": "", "name_type": "OTHER"},
            ],
            "federal_registrations": [],
            "state_licenses": [
                {
                    "regulator_name": "Texas SML",
                    "license_type": "MLO",
                    "license_number": "TX-1",
                    "issue_date": "2025-05-01",
                    "expiration_date": "2024-01-01",
                },
                {
                    "regulator_name": "Florida OFR",
                    "license_type": "MLO",
                    "license_number": None,
                    "original_issue_date": "2022-01-01",
                },
            ],
            "regulatory_actions": [
                {"action_source": None, "action_type": "Order"},
                {"action_source": "   ", "action_type": "Fine"},
                {"action_source": "STATE", "action_type": "Warning"},
            ],
            "employment_relationships": [
                {"company_nmls_id": "5555", "company_legal_name": "New Name Should Not Overwrite", "is_active": True},
                {"company_nmls_id": "6666", "company_legal_name": None, "is_active": True},
                {"company_nmls_id": None, "company_legal_name": "No ID Co", "is_active": True},
                {
                    "company_nmls_id": "5555",
                    "company_legal_name": "Existing Corp",
                    "start_date": "2025-01-01",
                    "end_date": "2024-01-01",
                },
            ],
            "office_locations": [],
        }

        summary = save_entity(record, connection=conn)
        self.assertEqual(summary["inserted"]["individuals"], 1)
        self.assertEqual(summary["skipped"]["individual_names"], 2)
        self.assertEqual(summary["skipped"]["individual_licenses"], 1)
        self.assertEqual(summary["inserted"]["individual_licenses"], 1)
        self.assertEqual(summary["inserted"]["individual_regulatory_actions"], 3)
        self.assertNotIn("individual_regulatory_actions", summary["skipped"])
        self.assertEqual(
            [r["action_source"] for r in conn.tables["individual_regulatory_actions"]],
            ["None", "None", "STATE"],
        )
        self.assertEqual(summary["inserted"]["employment_relationships"], 1)
        self.assertEqual(summary["skipped"]["employment_relationships"], 3)
        self.assertNotIn("companies", summary["inserted"])

        existing_company = conn.find_one("companies", nmls_id="5555")
        self.assertEqual(existing_company["legal_name"], "Existing Corp")
        self.assertEqual(existing_company["phone"], "800-111-2222")

    def test_individual_ambiguous_matches_are_skipped_with_warning(self):
        conn = FakeConnection()
        ind_id = conn.insert(
            "individuals",
            {
                **{col: None for col in REQUIRED_SCHEMA["individuals"] if col != "id"},
                "nmls_id": "300001",
            },
        )
        comp_id = conn.insert(
            "companies",
            {
                **{col: None for col in REQUIRED_SCHEMA["companies"] if col != "id"},
                "nmls_id": "400001",
                "legal_name": "Dup Co",
            },
        )
        for _ in range(2):
            conn.insert(
                "individual_licenses",
                {
                    "individual_id": ind_id,
                    "regulator_name": "California DFPI",
                    "license_type": "MLO",
                    "license_status": "Active",
                    "license_number": "DUP-1",
                    "issue_date": None,
                    "original_issue_date": None,
                    "expiration_date": None,
                    "authorized_to_conduct_business": None,
                    "status_date": None,
                    "renewed_through": None,
                    "regulator_url": None,
                    "complaint_url": None,
                },
            )
            conn.insert(
                "individual_regulatory_actions",
                {
                    "individual_id": ind_id,
                    "action_source": "STATE",
                    "authority_type": "DFPI",
                    "action_type": "Order",
                    "issue_date": date(2022, 1, 1),
                    "summary": "Dup",
                    "source_url": None,
                },
            )
            conn.insert(
                "employment_relationships",
                {
                    "company_id": comp_id,
                    "individual_id": ind_id,
                    "authorization_status": None,
                    "is_active": True,
                    "start_date": date(2020, 1, 1),
                    "end_date": None,
                },
            )

        summary = save_entity(
            {
                "entity_type": "INDIVIDUAL",
                "nmls_id": "300001",
                "individual": {"nmls_id": "300001"},
                "state_licenses": [
                    {"regulator_name": "California DFPI", "license_number": "DUP-1", "license_status": "Renewed"}
                ],
                "regulatory_actions": [
                    {
                        "action_source": "STATE",
                        "authority_type": "DFPI",
                        "action_type": "Order",
                        "issue_date": "2022-01-01",
                        "summary": "Dup",
                        "source_url": "https://example.org",
                    }
                ],
                "employment_relationships": [
                    {
                        "company_nmls_id": "400001",
                        "company_legal_name": "Dup Co",
                        "start_date": "2020-01-01",
                        "end_date": None,
                        "authorization_status": "Authorized",
                    }
                ],
            },
            connection=conn,
        )
        self.assertEqual(summary["skipped"]["individual_licenses"], 1)
        self.assertEqual(summary["skipped"]["individual_regulatory_actions"], 1)
        self.assertEqual(summary["skipped"]["employment_relationships"], 1)
        self.assertEqual(len([w for w in summary["warnings"] if "ambiguous" in w.lower()]), 3)

    def test_individual_rollback_on_database_error_and_redacts_password(self):
        conn = FakeConnection()
        conn.fail_on = "INSERT INTO individual_licenses"
        conn.fail_exc = RuntimeError("db error on postgres://u:mysecret@db/nmls")

        with self.assertRaises(PersistenceError) as ctx:
            save_entity(
                _sample_individual(),
                database_url="postgres://u:mysecret@db/nmls",
                connection=conn,
            )

        self.assertNotIn("mysecret", str(ctx.exception))
        self.assertEqual(conn.rollbacks, 1)
        self.assertEqual(conn.commits, 0)
        self.assertEqual(conn.tables["individuals"], [])
        self.assertEqual(conn.tables["individual_names"], [])

    def test_individual_office_locations_empty_and_status_history_edge_cases(self):
        conn = FakeConnection()
        record = {
            "entity_type": "INDIVIDUAL",
            "nmls_id": "400001",
            "individual": {"nmls_id": "400001", "first_name": "Alex"},
            "state_licenses": [
                {
                    "regulator_name": "Washington DFI",
                    "license_number": "WA-1",
                    "status_history": [
                        {
                            "agency": None,
                            "start_date": None,
                            "end_date": None,
                            "end_status_label": "Pending",
                            "authorized_to_conduct_business": None,
                        },
                        {
                            "agency": None,
                            "start_date": None,
                            "end_date": None,
                            "end_status_label": "Denied",
                            "authorized_to_conduct_business": False,
                        },
                        {
                            "agency": "WA DFI",
                            "start_date": "2024-05-01",
                            "end_date": "2024-01-01",
                            "authorized_to_conduct_business": True,
                        },
                        {},
                    ],
                }
            ],
            "office_locations": [
                {},
                {
                    "company_name": None,
                    "company_nmls_id": None,
                    "street_address": None,
                    "city_state_zip": None,
                    "phone": None,
                },
            ],
        }
        summary = save_entity(record, connection=conn)
        self.assertEqual(summary["inserted"]["individual_license_status_history"], 2)
        self.assertEqual(summary["skipped"]["individual_license_status_history"], 2)
        self.assertNotIn("individual_office_locations", summary["inserted"])
        self.assertNotIn("office_locations", summary["skipped"])
        self.assertFalse(any("office_locations" in w for w in summary["warnings"]))

    def test_long_strings_exceeding_legacy_varchar_limits_persist_in_full(self):
        conn = FakeConnection()
        long_300 = "L" * 300
        long_150 = "N" * 150
        ind = _sample_individual()
        ind["individual"]["first_name"] = long_150
        ind["state_licenses"][0]["license_number"] = long_150
        ind["office_locations"][0]["company_name"] = long_300
        ind["regulatory_actions"][0]["action_source"] = "S" * 80

        save_entity(ind, connection=conn)
        self.assertEqual(conn.tables["individuals"][0]["first_name"], long_150)
        state_lic = next(r for r in conn.tables["individual_licenses"] if r["regulator_name"] == "California DFPI")
        self.assertEqual(state_lic["license_number"], long_150)
        self.assertEqual(conn.tables["individual_office_locations"][0]["company_name"], long_300)
        self.assertEqual(conn.tables["individual_regulatory_actions"][0]["action_source"], "S" * 80)

        comp = _sample_company()
        comp["company"]["legal_name"] = long_300
        comp["company"]["fiscal_year_end"] = "F" * 60
        comp["licenses"][0]["trade_names"] = [long_300]
        save_entity(comp, connection=conn)
        stored_comp = conn.find_one("companies", nmls_id="3030")
        self.assertEqual(stored_comp["legal_name"], long_300)
        self.assertEqual(stored_comp["fiscal_year_end"], "F" * 60)
        self.assertEqual(conn.tables["company_license_trade_names"][0]["trade_name"], long_300)


class CompanyPersistenceTests(unittest.TestCase):
    def test_company_full_save_idempotent_repeat_and_exact_conflict_targets(self):
        conn = FakeConnection()
        record = _sample_company()

        first = save_entity(record, connection=conn)
        self.assertEqual(first["inserted"]["companies"], 1)
        self.assertEqual(first["inserted"]["company_names"], 3)
        self.assertEqual(first["inserted"]["regulators"], 1)
        self.assertEqual(first["inserted"]["resident_agents"], 1)
        self.assertEqual(first["inserted"]["company_licenses"], 1)
        self.assertEqual(first["inserted"]["company_license_trade_names"], 2)
        self.assertEqual(first["inserted"]["company_license_status_history"], 2)
        self.assertEqual(first["inserted"]["company_regulatory_actions"], 1)
        self.assertEqual(first["warnings"], [])

        all_sql = "\n".join(sql for sql, _ in conn.executed)
        self.assertIn("ON CONFLICT (nmls_id) DO UPDATE", all_sql)
        self.assertIn("ON CONFLICT (company_id, name_type, name) DO NOTHING", all_sql)
        self.assertIn("ON CONFLICT (name) DO UPDATE", all_sql)
        self.assertIn(
            "ON CONFLICT ( COALESCE(company_name, ''), COALESCE(agent_name, ''), "
            "COALESCE(title, ''), COALESCE(address, ''), COALESCE(phone, ''), COALESCE(fax, '') ) DO NOTHING",
            all_sql,
        )
        self.assertIn("ON CONFLICT (nmls_license_record_id) DO UPDATE", all_sql)
        self.assertIn("ON CONFLICT (company_license_id, trade_name) DO NOTHING", all_sql)
        self.assertIn(
            "ON CONFLICT (company_license_id, start_date, authorized_to_conduct_business) DO UPDATE",
            all_sql,
        )
        self.assertIn(
            "ON CONFLICT ( company_id, regulator_name, action_type, "
            "COALESCE(action_date, DATE '0001-01-01'), COALESCE(docket_number, '') ) DO UPDATE",
            all_sql,
        )

        second = save_entity(record, connection=conn)
        self.assertEqual(second["inserted"], {})
        self.assertEqual(second["updated"], {})
        self.assertEqual(second["unchanged"]["companies"], 1)
        self.assertEqual(second["unchanged"]["company_names"], 3)
        self.assertEqual(second["unchanged"]["regulators"], 1)
        self.assertEqual(second["unchanged"]["resident_agents"], 1)
        self.assertEqual(second["unchanged"]["company_licenses"], 1)
        self.assertEqual(second["unchanged"]["company_license_trade_names"], 2)
        self.assertEqual(second["unchanged"]["company_license_status_history"], 2)
        self.assertEqual(second["unchanged"]["company_regulatory_actions"], 1)

    def test_company_omitted_fields_preserve_existing_and_apply_new_non_null_false(self):
        conn = FakeConnection()
        save_entity(_sample_company(), connection=conn)

        later = {
            "entity_type": "COMPANY",
            "nmls_id": "3030",
            "company": {
                "nmls_id": "3030",
                "legal_name": "Example Mortgage Corp",
                "phone": None,
                "website": None,
                "has_regulatory_actions": False,
                "active_branch_count": 7,
            },
            "names": [],
            "licenses": [
                {
                    "nmls_license_record_id": 77001,
                    "license_name": "Residential Mortgage Lender",
                    "license_number": None,
                    "authorized_to_conduct_business": True,
                    "is_active": False,
                    "regulator": {"name": "New York DFS", "home_url": None, "complaint_url": None},
                    "resident_agent": {"company_name": None, "agent_name": None, "title": None, "address": None, "phone": None, "fax": None},
                    "trade_names": [],
                    "status_history": [
                        {
                            "start_date": "2021-01-01",
                            "end_date": "2025-12-31",
                            "end_status_label": None,
                            "authorized_to_conduct_business": True,
                        }
                    ],
                }
            ],
            "regulatory_actions": [],
        }

        summary = save_entity(later, connection=conn)
        self.assertEqual(summary["updated"]["companies"], 1)
        self.assertEqual(summary["updated"]["company_licenses"], 1)
        self.assertEqual(summary["updated"]["company_license_status_history"], 1)

        comp = conn.tables["companies"][0]
        self.assertEqual(comp["phone"], "800-555-0199")
        self.assertEqual(comp["website"], "https://example-mortgage.test")
        self.assertIs(comp["has_regulatory_actions"], False)
        self.assertEqual(comp["active_branch_count"], 7)

        lic = conn.tables["company_licenses"][0]
        self.assertEqual(lic["license_number"], "ML-77001")
        self.assertIs(lic["is_active"], False)
        self.assertIsNotNone(lic["resident_agent_id"])  # existing preserved
        self.assertEqual(len(conn.tables["resident_agents"]), 1)

        reg = conn.tables["regulators"][0]
        self.assertEqual(reg["home_url"], "https://www.dfs.ny.gov")

        hist = conn.find_one("company_license_status_history", start_date=date(2021, 1, 1))
        self.assertEqual(hist["end_date"], date(2025, 12, 31))
        self.assertEqual(hist["end_status_label"], "Present")

    def test_company_invalid_child_rows_are_skipped_while_valid_persist(self):
        conn = FakeConnection()
        record = _sample_company()
        record["names"].append({"name": "Bad Name", "name_type": "LEGAL"})
        record["licenses"].extend([
            {
                "nmls_license_record_id": None,
                "license_name": "Missing ID",
                "authorized_to_conduct_business": True,
                "is_active": True,
                "regulator": {"name": "Texas SML"},
            },
            {
                "nmls_license_record_id": 88001,
                "license_name": "Missing Auth",
                "authorized_to_conduct_business": None,
                "is_active": True,
                "regulator": {"name": "Texas SML"},
            },
            {
                "nmls_license_record_id": 88002,
                "license_name": "Bad Year",
                "authorized_to_conduct_business": True,
                "is_active": True,
                "renewed_through": 99999,
                "regulator": {"name": "Texas SML"},
            },
        ])
        record["licenses"][0]["status_history"].extend([
            {"start_date": None, "authorized_to_conduct_business": True},
            {"start_date": "2024-05-01", "end_date": "2024-01-01", "authorized_to_conduct_business": True},
        ])
        record["regulatory_actions"].append({"regulator_name": "NY DFS", "action_type": None})

        summary = save_entity(record, connection=conn)
        self.assertEqual(summary["inserted"]["companies"], 1)
        self.assertEqual(summary["inserted"]["company_names"], 3)
        self.assertEqual(summary["skipped"]["company_names"], 1)
        self.assertEqual(summary["inserted"]["company_licenses"], 1)
        self.assertEqual(summary["skipped"]["company_licenses"], 3)
        self.assertEqual(summary["inserted"]["company_license_status_history"], 2)
        self.assertEqual(summary["skipped"]["company_license_status_history"], 2)
        self.assertEqual(summary["inserted"]["company_regulatory_actions"], 1)
        self.assertEqual(summary["skipped"]["company_regulatory_actions"], 1)

    def test_company_rollback_on_database_error(self):
        conn = FakeConnection()
        conn.fail_on = "INSERT INTO company_regulatory_actions"
        conn.fail_exc = RuntimeError("failure password=supersecret")

        with self.assertRaises(PersistenceError) as ctx:
            save_entity(_sample_company(), connection=conn)

        self.assertNotIn("supersecret", str(ctx.exception))
        self.assertEqual(conn.rollbacks, 1)
        self.assertEqual(conn.tables["companies"], [])
        self.assertEqual(conn.tables["company_licenses"], [])


TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()


@unittest.skipUnless(TEST_DATABASE_URL, "Set TEST_DATABASE_URL to run PostgreSQL integration tests.")
class PostgresIntegrationTests(unittest.TestCase):
    def setUp(self):
        import psycopg

        self.psycopg = psycopg
        self.ind_nmls_id = "TEST_IND_PERSIST_900001"
        self.comp_nmls_id = "TEST_COMP_PERSIST_900002"
        self.emp_comp_nmls_id = "TEST_COMP_STUB_900003"
        self.license_record_id = 9999900001
        self._cleanup()

    def tearDown(self):
        self._cleanup()

    def _cleanup(self):
        with self.psycopg.connect(TEST_DATABASE_URL) as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(
                        "DELETE FROM companies WHERE nmls_id = ANY(%s)",
                        ([self.comp_nmls_id, self.emp_comp_nmls_id],),
                    )
                    cur.execute("DELETE FROM individuals WHERE nmls_id = %s", (self.ind_nmls_id,))
                    cur.execute(
                        "DELETE FROM regulators WHERE name = %s",
                        ("Test Integration Regulator",),
                    )
                    cur.execute(
                        "DELETE FROM resident_agents WHERE company_name = %s",
                        ("Test Integration Agent Co",),
                    )

    def test_postgres_round_trip_individual_and_company(self):
        ind = _sample_individual()
        ind["nmls_id"] = self.ind_nmls_id
        ind["individual"]["nmls_id"] = self.ind_nmls_id
        ind["employment_relationships"][0]["company_nmls_id"] = self.emp_comp_nmls_id

        comp = _sample_company()
        comp["nmls_id"] = self.comp_nmls_id
        comp["company"]["nmls_id"] = self.comp_nmls_id
        comp["licenses"][0]["nmls_license_record_id"] = self.license_record_id
        comp["licenses"][0]["regulator"]["name"] = "Test Integration Regulator"
        comp["licenses"][0]["resident_agent"]["company_name"] = "Test Integration Agent Co"
        comp["regulatory_actions"][0]["regulator_name"] = "Test Integration Regulator"

        first_ind = save_entity(ind, database_url=TEST_DATABASE_URL)
        second_ind = save_entity(ind, database_url=TEST_DATABASE_URL)
        self.assertEqual(first_ind["inserted"]["individuals"], 1)
        self.assertEqual(first_ind["inserted"]["individual_license_status_history"], 2)
        self.assertEqual(first_ind["inserted"]["individual_office_locations"], 1)
        self.assertEqual(second_ind["unchanged"]["individuals"], 1)
        self.assertEqual(second_ind["unchanged"]["individual_license_status_history"], 2)
        self.assertEqual(second_ind["unchanged"]["individual_office_locations"], 1)

        first_comp = save_entity(comp, database_url=TEST_DATABASE_URL)
        second_comp = save_entity(comp, database_url=TEST_DATABASE_URL)
        self.assertEqual(first_comp["inserted"]["companies"], 1)
        self.assertEqual(second_comp["unchanged"]["companies"], 1)
        self.assertEqual(second_comp["unchanged"]["company_licenses"], 1)
        self.assertEqual(second_comp["unchanged"]["resident_agents"], 1)
        self.assertEqual(second_comp["unchanged"]["company_regulatory_actions"], 1)

    def test_postgres_migration_005_text_columns_none_source_and_long_values(self):
        long_legal = "L" * 300
        ind = _sample_individual()
        ind["nmls_id"] = self.ind_nmls_id
        ind["individual"]["nmls_id"] = self.ind_nmls_id
        ind["individual"]["first_name"] = "F" * 150
        ind["employment_relationships"][0]["company_nmls_id"] = self.emp_comp_nmls_id
        ind["regulatory_actions"].append({"action_source": None, "action_type": "Order"})

        comp = _sample_company()
        comp["nmls_id"] = self.comp_nmls_id
        comp["company"]["nmls_id"] = self.comp_nmls_id
        comp["company"]["legal_name"] = long_legal
        comp["licenses"][0]["nmls_license_record_id"] = self.license_record_id
        comp["licenses"][0]["regulator"]["name"] = "Test Integration Regulator"
        comp["licenses"][0]["resident_agent"]["company_name"] = "Test Integration Agent Co"
        comp["regulatory_actions"][0]["regulator_name"] = "Test Integration Regulator"

        save_entity(ind, database_url=TEST_DATABASE_URL)
        save_entity(comp, database_url=TEST_DATABASE_URL)

        with self.psycopg.connect(TEST_DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT table_name, column_name, data_type, is_nullable
                    FROM information_schema.columns
                    WHERE table_schema = current_schema()
                      AND (
                        (table_name = 'individual_licenses' AND column_name IN ('regulator_name', 'renewed_through', 'regulator_url', 'complaint_url'))
                        OR (table_name = 'companies' AND column_name = 'legal_name')
                        OR (table_name = 'individuals' AND column_name = 'first_name')
                        OR (table_name = 'individual_regulatory_actions' AND column_name = 'action_source')
                      )
                    """
                )
                meta = {(t, c): (dt, nul) for t, c, dt, nul in cur.fetchall()}
                self.assertEqual(meta[("individual_licenses", "regulator_name")], ("text", "YES"))
                self.assertEqual(meta[("companies", "legal_name")][0], "text")
                self.assertEqual(meta[("individuals", "first_name")][0], "text")
                self.assertEqual(meta[("individual_regulatory_actions", "action_source")][0], "text")

                cur.execute(
                    """
                    SELECT action_source
                    FROM individual_regulatory_actions ira
                    JOIN individuals i ON i.id = ira.individual_id
                    WHERE i.nmls_id = %s
                    """,
                    (self.ind_nmls_id,),
                )
                sources = {row[0] for row in cur.fetchall()}
                self.assertIn("None", sources)

                cur.execute(
                    "SELECT legal_name FROM companies WHERE nmls_id = %s",
                    (self.comp_nmls_id,),
                )
                self.assertEqual(cur.fetchone()[0], long_legal)


if __name__ == "__main__":
    unittest.main()
