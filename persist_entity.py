"""Standalone PostgreSQL persistence for parsed NMLS entity records.

Uses direct ``psycopg`` v3 and ``DATABASE_URL`` (no Django bootstrap, no DDL).
Persists ``INDIVIDUAL`` and ``COMPANY`` dictionaries returned by
``scraping.parse_entity_html()`` into the tables defined by
``migrations/003_nmls_scraping_schema.sql``,
``migrations/004_company_nmls_details.sql``, and
``migrations/005_expand_nmls_schema.sql``.
"""

from __future__ import annotations

import os
import re
from datetime import date, datetime
from typing import Any
from urllib.parse import quote, unquote, urlsplit

from dotenv import load_dotenv


class PersistenceError(RuntimeError):
    """Base error raised when persisting a scraped NMLS entity fails."""


class DatabaseConfigError(PersistenceError):
    """Raised when DATABASE_URL is missing or blank."""


class SchemaCompatibilityError(PersistenceError):
    """Raised when required PostgreSQL tables or columns are missing."""


REQUIRED_SCHEMA: dict[str, tuple[str, ...]] = {
    "individuals": (
        "id",
        "nmls_id",
        "first_name",
        "middle_name",
        "last_name",
        "other_names",
        "prior_other_names",
        "prior_legal_names",
        "phone",
        "fax",
    ),
    "individual_names": (
        "id",
        "individual_id",
        "name",
        "name_type",
    ),
    "individual_licenses": (
        "id",
        "individual_id",
        "regulator_name",
        "license_type",
        "license_status",
        "license_number",
        "issue_date",
        "original_issue_date",
        "expiration_date",
        "authorized_to_conduct_business",
        "status_date",
        "renewed_through",
        "regulator_url",
        "complaint_url",
    ),
    "individual_license_status_history": (
        "id",
        "individual_license_id",
        "agency",
        "start_date",
        "end_date",
        "end_status_label",
        "authorized_to_conduct_business",
        "temporary_authority_begin_date",
    ),
    "individual_office_locations": (
        "id",
        "individual_id",
        "company_name",
        "company_nmls_id",
        "street_address",
        "city_state_zip",
        "phone",
    ),
    "individual_regulatory_actions": (
        "id",
        "individual_id",
        "action_source",
        "authority_type",
        "action_type",
        "issue_date",
        "summary",
        "source_url",
    ),
    "employment_relationships": (
        "id",
        "company_id",
        "individual_id",
        "authorization_status",
        "is_active",
        "start_date",
        "end_date",
    ),
    "companies": (
        "id",
        "nmls_id",
        "legal_name",
        "trade_name",
        "phone",
        "fax",
        "website",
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
    ),
    "company_names": (
        "id",
        "company_id",
        "name",
        "name_type",
    ),
    "regulators": (
        "id",
        "name",
        "home_url",
        "complaint_url",
    ),
    "resident_agents": (
        "id",
        "company_name",
        "agent_name",
        "title",
        "address",
        "phone",
        "fax",
    ),
    "company_licenses": (
        "id",
        "company_id",
        "nmls_license_record_id",
        "regulator_id",
        "resident_agent_id",
        "license_name",
        "license_number",
        "authorized_to_conduct_business",
        "is_active",
        "original_issue_date",
        "license_status",
        "status_date",
        "renewed_through",
    ),
    "company_license_trade_names": (
        "id",
        "company_license_id",
        "trade_name",
    ),
    "company_license_status_history": (
        "id",
        "company_license_id",
        "start_date",
        "end_date",
        "end_status_label",
        "authorized_to_conduct_business",
    ),
    "company_regulatory_actions": (
        "id",
        "company_id",
        "regulator_name",
        "regulator_url",
        "action_type",
        "action_date",
        "multi_state_action_id",
        "docket_number",
        "document_title",
        "document_url",
    ),
}

INDIVIDUAL_NAME_TYPES = frozenset({"LEGAL", "OTHER", "PRIOR_LEGAL", "PRIOR_OTHER"})
COMPANY_NAME_TYPES = frozenset({"OTHER_TRADE", "PRIOR_OTHER_TRADE", "PRIOR_LEGAL"})

_URI_PASSWORD_RE = re.compile(r"(postgres(?:ql)?://[^/\s@:]+:)([^@\s]+)(@)", re.IGNORECASE)
_CONNINFO_PASSWORD_RE = re.compile(
    r"(?i)(password\s*=\s*)('(?:\\.|[^'])*'|\"(?:\\.|[^\"])*\"|\S+)"
)
_SMALLINT_MIN = -32768
_SMALLINT_MAX = 32767


def _load_database_url(database_url: str | None = None) -> str:
    """Resolve DATABASE_URL from an explicit argument, environment, or .env."""
    if database_url is not None:
        resolved = database_url.strip()
        if not resolved:
            raise DatabaseConfigError(
                "DATABASE_URL is not configured. Set DATABASE_URL in the environment or .env file."
            )
        return resolved

    env_value = os.environ.get("DATABASE_URL", "").strip()
    if not env_value:
        load_dotenv()
        env_value = os.environ.get("DATABASE_URL", "").strip()

    if not env_value:
        raise DatabaseConfigError(
            "DATABASE_URL is not configured. Set DATABASE_URL in the environment or .env file."
        )
    return env_value


def _redact_error(exc: BaseException | str, database_url: str | None = None) -> str:
    """Format an error message without exposing database URLs or passwords."""
    message = str(exc)
    if database_url:
        stripped_url = database_url.strip()
        if stripped_url:
            message = message.replace(stripped_url, "[REDACTED_DATABASE_URL]")
        try:
            parsed = urlsplit(stripped_url)
        except ValueError:
            parsed = None
        if parsed and parsed.password:
            variants = {
                parsed.password,
                unquote(parsed.password),
                quote(parsed.password, safe=""),
            }
            for secret in sorted((v for v in variants if v), key=len, reverse=True):
                message = message.replace(secret, "[REDACTED]")
        conninfo_match = _CONNINFO_PASSWORD_RE.search(stripped_url)
        if conninfo_match:
            raw_pw = conninfo_match.group(2)
            unquoted_pw = raw_pw[1:-1] if len(raw_pw) >= 2 and raw_pw[0] == raw_pw[-1] and raw_pw[0] in ("'", '"') else raw_pw
            for secret in sorted((v for v in (raw_pw, unquoted_pw) if v), key=len, reverse=True):
                message = message.replace(secret, "[REDACTED]")

    message = _URI_PASSWORD_RE.sub(r"\1[REDACTED]\3", message)
    message = _CONNINFO_PASSWORD_RE.sub(r"\1[REDACTED]", message)
    return message


def _new_summary(entity_type: str, nmls_id: str) -> dict[str, Any]:
    """Create an empty structured persistence summary dictionary."""
    return {
        "entity_type": entity_type,
        "nmls_id": nmls_id,
        "status": "saved",
        "inserted": {},
        "updated": {},
        "unchanged": {},
        "skipped": {},
        "warnings": [],
    }


def _inc(summary: dict[str, Any], bucket: str, table: str, amount: int = 1) -> None:
    counts: dict[str, int] = summary[bucket]
    counts[table] = counts.get(table, 0) + amount


def _warn(summary: dict[str, Any], message: str, *, skip_table: str | None = None, skip_count: int = 1) -> None:
    summary["warnings"].append(message)
    if skip_table is not None:
        _inc(summary, "skipped", skip_table, skip_count)


def _format_counts(counts: dict[str, int]) -> str:
    if not counts:
        return "none"
    return ", ".join(f"{table}={count}" for table, count in sorted(counts.items()))


def format_save_summary(summary: dict[str, Any]) -> str:
    """Format a structured save summary for console reporting."""
    lines = [
        f"Persistence {summary.get('status', 'unknown')} for "
        f"{summary.get('entity_type')} {summary.get('nmls_id')}:",
        f"  inserted: {_format_counts(summary.get('inserted', {}))}",
        f"  updated: {_format_counts(summary.get('updated', {}))}",
        f"  unchanged: {_format_counts(summary.get('unchanged', {}))}",
        f"  skipped: {_format_counts(summary.get('skipped', {}))}",
    ]
    warnings = summary.get("warnings") or []
    if warnings:
        lines.append(f"  warnings ({len(warnings)}):")
        for warning in warnings:
            lines.append(f"    - {warning}")
    return "\n".join(lines)


def check_schema_compatibility(
    conn: Any,
    required_schema: dict[str, tuple[str, ...]] = REQUIRED_SCHEMA,
) -> None:
    """Verify required tables and columns exist in the active schema before writes."""
    table_names = list(required_schema.keys())
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT table_name, column_name
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = ANY(%s)
            """,
            (table_names,),
        )
        rows = cur.fetchall()

    existing: dict[str, set[str]] = {}
    for table_name, column_name in rows:
        existing.setdefault(table_name, set()).add(column_name)

    missing_tables: list[str] = []
    missing_columns: list[str] = []
    for table_name, required_cols in required_schema.items():
        cols = existing.get(table_name)
        if cols is None:
            missing_tables.append(table_name)
            continue
        for col in required_cols:
            if col not in cols:
                missing_columns.append(f"{table_name}.{col}")

    if missing_tables or missing_columns:
        parts: list[str] = ["Incompatible PostgreSQL schema."]
        if missing_tables:
            parts.append(f"Missing tables: {', '.join(missing_tables)}.")
        if missing_columns:
            parts.append(f"Missing columns: {', '.join(missing_columns)}.")
        raise SchemaCompatibilityError(" ".join(parts))


def _clean_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    cleaned = str(value).strip()
    return cleaned or None


def _parse_date(value: Any, label: str) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    cleaned = _clean_str(value)
    if cleaned is None:
        return None
    try:
        return date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(f"Invalid {label} date {value!r}") from exc


def _parse_int(value: Any, label: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"Invalid {label} integer {value!r}")
    if isinstance(value, int):
        return value
    cleaned = _clean_str(value)
    if cleaned is None:
        return None
    try:
        return int(cleaned.replace(",", ""))
    except ValueError as exc:
        raise ValueError(f"Invalid {label} integer {value!r}") from exc


def _parse_bool(value: Any, label: str) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    raise ValueError(f"Invalid {label} boolean {value!r}")


def _check_date_order(
    start: date | None,
    end: date | None,
    start_label: str,
    end_label: str,
) -> str | None:
    if start is not None and end is not None and end < start:
        return f"{end_label} ({end.isoformat()}) precedes {start_label} ({start.isoformat()})"
    return None


def _persist_individual(cur: Any, record: dict[str, Any], summary: dict[str, Any]) -> None:
    nmls_id = summary["nmls_id"]
    ind = record.get("individual") or {}
    if not isinstance(ind, dict):
        raise PersistenceError(f"Invalid 'individual' payload for NMLS ID {nmls_id}")

    # Intentionally ignore parser-only fields: display_name, has_regulatory_actions.
    values = (
        nmls_id,
        _clean_str(ind.get("first_name")),
        _clean_str(ind.get("middle_name")),
        _clean_str(ind.get("last_name")),
        _clean_str(ind.get("other_names")),
        _clean_str(ind.get("prior_other_names")),
        _clean_str(ind.get("prior_legal_names")),
        _clean_str(ind.get("phone")),
        _clean_str(ind.get("fax")),
    )
    individual_id = _upsert_individual(cur, values, summary)

    _persist_individual_names(cur, individual_id, record.get("names") or [], summary)

    licenses = list(record.get("federal_registrations") or []) + list(record.get("state_licenses") or [])
    _persist_individual_licenses(cur, individual_id, licenses, summary)

    _persist_individual_regulatory_actions(
        cur, individual_id, record.get("regulatory_actions") or [], summary
    )
    _persist_employment_relationships(
        cur, individual_id, record.get("employment_relationships") or [], summary
    )

    _persist_individual_office_locations(
        cur, individual_id, record.get("office_locations") or [], summary
    )


def _upsert_individual(cur: Any, values: tuple[Any, ...], summary: dict[str, Any]) -> int:
    nmls_id = values[0]
    cur.execute(
        """
        INSERT INTO individuals (
            nmls_id, first_name, middle_name, last_name,
            other_names, prior_other_names, prior_legal_names, phone, fax
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (nmls_id) DO UPDATE SET
            first_name = COALESCE(EXCLUDED.first_name, individuals.first_name),
            middle_name = COALESCE(EXCLUDED.middle_name, individuals.middle_name),
            last_name = COALESCE(EXCLUDED.last_name, individuals.last_name),
            other_names = COALESCE(EXCLUDED.other_names, individuals.other_names),
            prior_other_names = COALESCE(EXCLUDED.prior_other_names, individuals.prior_other_names),
            prior_legal_names = COALESCE(EXCLUDED.prior_legal_names, individuals.prior_legal_names),
            phone = COALESCE(EXCLUDED.phone, individuals.phone),
            fax = COALESCE(EXCLUDED.fax, individuals.fax)
        WHERE
            individuals.first_name IS DISTINCT FROM COALESCE(EXCLUDED.first_name, individuals.first_name)
            OR individuals.middle_name IS DISTINCT FROM COALESCE(EXCLUDED.middle_name, individuals.middle_name)
            OR individuals.last_name IS DISTINCT FROM COALESCE(EXCLUDED.last_name, individuals.last_name)
            OR individuals.other_names IS DISTINCT FROM COALESCE(EXCLUDED.other_names, individuals.other_names)
            OR individuals.prior_other_names IS DISTINCT FROM COALESCE(EXCLUDED.prior_other_names, individuals.prior_other_names)
            OR individuals.prior_legal_names IS DISTINCT FROM COALESCE(EXCLUDED.prior_legal_names, individuals.prior_legal_names)
            OR individuals.phone IS DISTINCT FROM COALESCE(EXCLUDED.phone, individuals.phone)
            OR individuals.fax IS DISTINCT FROM COALESCE(EXCLUDED.fax, individuals.fax)
        RETURNING id, (xmax = 0) AS was_inserted
        """,
        values,
    )
    row = cur.fetchone()
    if row is not None:
        individual_id, was_inserted = row[0], bool(row[1])
        _inc(summary, "inserted" if was_inserted else "updated", "individuals")
        return individual_id

    cur.execute("SELECT id FROM individuals WHERE nmls_id = %s", (nmls_id,))
    existing = cur.fetchone()
    if existing is None:
        raise PersistenceError(f"Failed to locate individual row for NMLS ID {nmls_id}")
    _inc(summary, "unchanged", "individuals")
    return existing[0]


def _persist_individual_names(
    cur: Any,
    individual_id: int,
    names: list[dict[str, Any]],
    summary: dict[str, Any],
) -> None:
    for item in names:
        name = _clean_str(item.get("name")) if isinstance(item, dict) else None
        name_type = _clean_str(item.get("name_type")) if isinstance(item, dict) else None
        if not name or not name_type:
            _warn(
                summary,
                f"Skipped individual_names row missing name or name_type: {item!r}",
                skip_table="individual_names",
            )
            continue
        if name_type not in INDIVIDUAL_NAME_TYPES:
            _warn(
                summary,
                f"Skipped individual_names row with invalid name_type {name_type!r}: {name!r}",
                skip_table="individual_names",
            )
            continue

        cur.execute(
            """
            SELECT id
            FROM individual_names
            WHERE individual_id = %s AND name_type = %s AND name = %s
            """,
            (individual_id, name_type, name),
        )
        matches = cur.fetchall()
        if matches:
            _inc(summary, "unchanged", "individual_names")
            continue

        cur.execute(
            """
            INSERT INTO individual_names (individual_id, name, name_type)
            VALUES (%s, %s, %s)
            """,
            (individual_id, name, name_type),
        )
        _inc(summary, "inserted", "individual_names")


def _persist_individual_licenses(
    cur: Any,
    individual_id: int,
    licenses: list[dict[str, Any]],
    summary: dict[str, Any],
) -> None:
    for item in licenses:
        if not isinstance(item, dict):
            _warn(summary, f"Skipped malformed individual_licenses row: {item!r}", skip_table="individual_licenses")
            continue
        regulator_name = _clean_str(item.get("regulator_name"))
        license_type = _clean_str(item.get("license_type"))
        license_status = _clean_str(item.get("license_status"))
        license_number = _clean_str(item.get("license_number"))
        renewed_through = _clean_str(item.get("renewed_through"))
        regulator_url = _clean_str(item.get("regulator_url"))
        complaint_url = _clean_str(item.get("complaint_url"))
        try:
            issue_date = _parse_date(item.get("issue_date"), "issue_date")
            original_issue_date = _parse_date(item.get("original_issue_date"), "original_issue_date")
            expiration_date = _parse_date(item.get("expiration_date"), "expiration_date")
            authorized = _parse_bool(
                item.get("authorized_to_conduct_business"),
                "authorized_to_conduct_business",
            )
            status_date = _parse_date(item.get("status_date"), "status_date")
        except ValueError as exc:
            _warn(
                summary,
                f"Skipped individual_licenses row for {regulator_name!r}: {exc}",
                skip_table="individual_licenses",
            )
            continue

        date_err = _check_date_order(issue_date, expiration_date, "issue_date", "expiration_date")
        if date_err:
            _warn(
                summary,
                f"Skipped individual_licenses row for {regulator_name!r}: {date_err}",
                skip_table="individual_licenses",
            )
            continue

        if license_number is not None:
            cur.execute(
                """
                SELECT id, license_type, license_status, license_number,
                       issue_date, original_issue_date, expiration_date,
                       authorized_to_conduct_business, status_date,
                       renewed_through, regulator_url, complaint_url
                FROM individual_licenses
                WHERE individual_id = %s
                  AND regulator_name IS NOT DISTINCT FROM %s
                  AND license_number = %s
                """,
                (individual_id, regulator_name, license_number),
            )
        else:
            cur.execute(
                """
                SELECT id, license_type, license_status, license_number,
                       issue_date, original_issue_date, expiration_date,
                       authorized_to_conduct_business, status_date,
                       renewed_through, regulator_url, complaint_url
                FROM individual_licenses
                WHERE individual_id = %s
                  AND regulator_name IS NOT DISTINCT FROM %s
                  AND license_type IS NOT DISTINCT FROM %s
                  AND original_issue_date IS NOT DISTINCT FROM %s
                """,
                (individual_id, regulator_name, license_type, original_issue_date),
            )

        matches = cur.fetchall()
        if len(matches) > 1:
            _warn(
                summary,
                f"Skipped ambiguous individual_licenses match ({len(matches)} existing rows) "
                f"for regulator={regulator_name!r}, license_number={license_number!r}, "
                f"license_type={license_type!r}.",
                skip_table="individual_licenses",
            )
            continue

        incoming_vals = (
            license_type,
            license_status,
            license_number,
            issue_date,
            original_issue_date,
            expiration_date,
            authorized,
            status_date,
            renewed_through,
            regulator_url,
            complaint_url,
        )

        if len(matches) == 0:
            cur.execute(
                """
                INSERT INTO individual_licenses (
                    individual_id, regulator_name, license_type, license_status,
                    license_number, issue_date, original_issue_date, expiration_date,
                    authorized_to_conduct_business, status_date,
                    renewed_through, regulator_url, complaint_url
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (individual_id, regulator_name, *incoming_vals),
            )
            inserted_row = cur.fetchone()
            if inserted_row is None:
                raise PersistenceError(
                    f"Failed to retrieve id for inserted individual_licenses row ({regulator_name!r})"
                )
            row_id = inserted_row[0]
            _inc(summary, "inserted", "individual_licenses")
            _persist_individual_license_status_history(
                cur, row_id, item.get("status_history") or [], summary
            )
            continue

        row = matches[0]
        row_id = row[0]
        existing_vals = row[1:12]
        merged_vals = tuple(
            new if new is not None else old
            for new, old in zip(incoming_vals, existing_vals)
        )
        merged_date_err = _check_date_order(
            merged_vals[3], merged_vals[5], "issue_date", "expiration_date"
        )
        if merged_date_err:
            _warn(
                summary,
                f"Skipped individual_licenses update for {regulator_name!r}: {merged_date_err}",
                skip_table="individual_licenses",
            )
            continue

        if merged_vals == existing_vals:
            _inc(summary, "unchanged", "individual_licenses")
        else:
            cur.execute(
                """
                UPDATE individual_licenses
                SET license_type = COALESCE(%s, license_type),
                    license_status = COALESCE(%s, license_status),
                    license_number = COALESCE(%s, license_number),
                    issue_date = COALESCE(%s, issue_date),
                    original_issue_date = COALESCE(%s, original_issue_date),
                    expiration_date = COALESCE(%s, expiration_date),
                    authorized_to_conduct_business = COALESCE(%s, authorized_to_conduct_business),
                    status_date = COALESCE(%s, status_date),
                    renewed_through = COALESCE(%s, renewed_through),
                    regulator_url = COALESCE(%s, regulator_url),
                    complaint_url = COALESCE(%s, complaint_url)
                WHERE id = %s
                """,
                (*incoming_vals, row_id),
            )
            _inc(summary, "updated", "individual_licenses")

        _persist_individual_license_status_history(
            cur, row_id, item.get("status_history") or [], summary
        )


def _persist_individual_license_status_history(
    cur: Any,
    individual_license_id: int,
    history: list[dict[str, Any]],
    summary: dict[str, Any],
) -> None:
    for item in history:
        if not isinstance(item, dict):
            _warn(
                summary,
                f"Skipped malformed individual_license_status_history row on license "
                f"{individual_license_id}: {item!r}",
                skip_table="individual_license_status_history",
            )
            continue

        agency = _clean_str(item.get("agency"))
        end_status_label = _clean_str(item.get("end_status_label"))
        try:
            start_date = _parse_date(item.get("start_date"), "start_date")
            end_date = _parse_date(item.get("end_date"), "end_date")
            authorized = _parse_bool(
                item.get("authorized_to_conduct_business"),
                "authorized_to_conduct_business",
            )
            temporary_authority_begin_date = _parse_date(
                item.get("temporary_authority_begin_date"),
                "temporary_authority_begin_date",
            )
        except ValueError as exc:
            _warn(
                summary,
                f"Skipped individual_license_status_history row on license "
                f"{individual_license_id}: {exc}",
                skip_table="individual_license_status_history",
            )
            continue

        if all(
            val is None
            for val in (
                agency,
                start_date,
                end_date,
                end_status_label,
                authorized,
                temporary_authority_begin_date,
            )
        ):
            _warn(
                summary,
                f"Skipped empty individual_license_status_history row on license {individual_license_id}.",
                skip_table="individual_license_status_history",
            )
            continue

        date_err = _check_date_order(start_date, end_date, "start_date", "end_date")
        if date_err:
            _warn(
                summary,
                f"Skipped individual_license_status_history row on license "
                f"{individual_license_id}: {date_err}",
                skip_table="individual_license_status_history",
            )
            continue

        cur.execute(
            """
            INSERT INTO individual_license_status_history (
                individual_license_id, agency, start_date, end_date,
                end_status_label, authorized_to_conduct_business, temporary_authority_begin_date
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (
                individual_license_id,
                COALESCE(agency, ''),
                COALESCE(start_date, DATE '0001-01-01'),
                (CASE
                    WHEN authorized_to_conduct_business IS TRUE THEN 1
                    WHEN authorized_to_conduct_business IS FALSE THEN 0
                    ELSE -1
                END)
            ) DO UPDATE SET
                end_date = COALESCE(EXCLUDED.end_date, individual_license_status_history.end_date),
                end_status_label = COALESCE(
                    EXCLUDED.end_status_label,
                    individual_license_status_history.end_status_label
                ),
                temporary_authority_begin_date = COALESCE(
                    EXCLUDED.temporary_authority_begin_date,
                    individual_license_status_history.temporary_authority_begin_date
                )
            WHERE
                individual_license_status_history.end_date IS DISTINCT FROM COALESCE(
                    EXCLUDED.end_date,
                    individual_license_status_history.end_date
                )
                OR individual_license_status_history.end_status_label IS DISTINCT FROM COALESCE(
                    EXCLUDED.end_status_label,
                    individual_license_status_history.end_status_label
                )
                OR individual_license_status_history.temporary_authority_begin_date IS DISTINCT FROM COALESCE(
                    EXCLUDED.temporary_authority_begin_date,
                    individual_license_status_history.temporary_authority_begin_date
                )
            RETURNING id, (xmax = 0) AS was_inserted
            """,
            (
                individual_license_id,
                agency,
                start_date,
                end_date,
                end_status_label,
                authorized,
                temporary_authority_begin_date,
            ),
        )
        row = cur.fetchone()
        if row is not None:
            _inc(
                summary,
                "inserted" if bool(row[1]) else "updated",
                "individual_license_status_history",
            )
        else:
            _inc(summary, "unchanged", "individual_license_status_history")


def _persist_individual_office_locations(
    cur: Any,
    individual_id: int,
    locations: list[dict[str, Any]],
    summary: dict[str, Any],
) -> None:
    for item in locations:
        if not isinstance(item, dict):
            _warn(
                summary,
                f"Skipped malformed individual_office_locations row: {item!r}",
                skip_table="individual_office_locations",
            )
            continue

        values = (
            _clean_str(item.get("company_name")),
            _clean_str(item.get("company_nmls_id")),
            _clean_str(item.get("street_address")),
            _clean_str(item.get("city_state_zip")),
            _clean_str(item.get("phone")),
        )
        if all(val is None for val in values):
            continue

        cur.execute(
            """
            INSERT INTO individual_office_locations (
                individual_id, company_name, company_nmls_id,
                street_address, city_state_zip, phone
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (
                individual_id,
                COALESCE(company_name, ''),
                COALESCE(company_nmls_id, ''),
                COALESCE(street_address, ''),
                COALESCE(city_state_zip, ''),
                COALESCE(phone, '')
            ) DO NOTHING
            RETURNING id
            """,
            (individual_id, *values),
        )
        if cur.fetchone() is not None:
            _inc(summary, "inserted", "individual_office_locations")
        else:
            _inc(summary, "unchanged", "individual_office_locations")


def _persist_individual_regulatory_actions(
    cur: Any,
    individual_id: int,
    actions: list[dict[str, Any]],
    summary: dict[str, Any],
) -> None:
    for item in actions:
        if not isinstance(item, dict):
            _warn(
                summary,
                f"Skipped malformed individual_regulatory_actions row: {item!r}",
                skip_table="individual_regulatory_actions",
            )
            continue
        action_source = _clean_str(item.get("action_source")) or "None"

        authority_type = _clean_str(item.get("authority_type"))
        action_type = _clean_str(item.get("action_type"))
        summary_text = _clean_str(item.get("summary"))
        source_url = _clean_str(item.get("source_url"))
        try:
            issue_date = _parse_date(item.get("issue_date"), "issue_date")
        except ValueError as exc:
            _warn(
                summary,
                f"Skipped individual_regulatory_actions row for {action_source!r}: {exc}",
                skip_table="individual_regulatory_actions",
            )
            continue

        cur.execute(
            """
            SELECT id, source_url
            FROM individual_regulatory_actions
            WHERE individual_id = %s
              AND action_source = %s
              AND authority_type IS NOT DISTINCT FROM %s
              AND action_type IS NOT DISTINCT FROM %s
              AND issue_date IS NOT DISTINCT FROM %s
              AND summary IS NOT DISTINCT FROM %s
            """,
            (individual_id, action_source, authority_type, action_type, issue_date, summary_text),
        )
        matches = cur.fetchall()
        if len(matches) > 1:
            _warn(
                summary,
                f"Skipped ambiguous individual_regulatory_actions match ({len(matches)} existing rows) "
                f"for source={action_source!r}, action_type={action_type!r}.",
                skip_table="individual_regulatory_actions",
            )
            continue

        if len(matches) == 0:
            cur.execute(
                """
                INSERT INTO individual_regulatory_actions (
                    individual_id, action_source, authority_type, action_type,
                    issue_date, summary, source_url
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    individual_id,
                    action_source,
                    authority_type,
                    action_type,
                    issue_date,
                    summary_text,
                    source_url,
                ),
            )
            _inc(summary, "inserted", "individual_regulatory_actions")
            continue

        row_id, existing_url = matches[0][0], matches[0][1]
        if source_url is not None and source_url != existing_url:
            cur.execute(
                """
                UPDATE individual_regulatory_actions
                SET source_url = COALESCE(%s, source_url)
                WHERE id = %s
                """,
                (source_url, row_id),
            )
            _inc(summary, "updated", "individual_regulatory_actions")
        else:
            _inc(summary, "unchanged", "individual_regulatory_actions")


def _resolve_company_stub(
    cur: Any,
    company_nmls_id: str,
    company_legal_name: str,
    summary: dict[str, Any],
) -> int:
    cur.execute(
        """
        INSERT INTO companies (nmls_id, legal_name)
        VALUES (%s, %s)
        ON CONFLICT (nmls_id) DO NOTHING
        RETURNING id
        """,
        (company_nmls_id, company_legal_name),
    )
    row = cur.fetchone()
    if row is not None:
        _inc(summary, "inserted", "companies")
        return row[0]

    cur.execute("SELECT id FROM companies WHERE nmls_id = %s", (company_nmls_id,))
    existing = cur.fetchone()
    if existing is None:
        raise PersistenceError(f"Failed to resolve company stub for NMLS ID {company_nmls_id}")
    return existing[0]


def _persist_employment_relationships(
    cur: Any,
    individual_id: int,
    relationships: list[dict[str, Any]],
    summary: dict[str, Any],
) -> None:
    for item in relationships:
        if not isinstance(item, dict):
            _warn(
                summary,
                f"Skipped malformed employment_relationships row: {item!r}",
                skip_table="employment_relationships",
            )
            continue

        company_nmls_id = _clean_str(item.get("company_nmls_id"))
        company_legal_name = _clean_str(item.get("company_legal_name"))
        if not company_nmls_id or not company_legal_name:
            _warn(
                summary,
                "Skipped employment_relationships row missing required company_nmls_id or "
                f"company_legal_name (nmls_id={company_nmls_id!r}, legal_name={company_legal_name!r}).",
                skip_table="employment_relationships",
            )
            continue

        authorization_status = _clean_str(item.get("authorization_status"))
        try:
            start_date = _parse_date(item.get("start_date"), "start_date")
            end_date = _parse_date(item.get("end_date"), "end_date")
            is_active = _parse_bool(item.get("is_active"), "is_active")
        except ValueError as exc:
            _warn(
                summary,
                f"Skipped employment_relationships row for company {company_nmls_id!r}: {exc}",
                skip_table="employment_relationships",
            )
            continue

        date_err = _check_date_order(start_date, end_date, "start_date", "end_date")
        if date_err:
            _warn(
                summary,
                f"Skipped employment_relationships row for company {company_nmls_id!r}: {date_err}",
                skip_table="employment_relationships",
            )
            continue

        company_id = _resolve_company_stub(cur, company_nmls_id, company_legal_name, summary)
        cur.execute(
            """
            SELECT id, authorization_status, is_active
            FROM employment_relationships
            WHERE company_id = %s
              AND individual_id = %s
              AND start_date IS NOT DISTINCT FROM %s
              AND end_date IS NOT DISTINCT FROM %s
            """,
            (company_id, individual_id, start_date, end_date),
        )
        matches = cur.fetchall()
        if len(matches) > 1:
            _warn(
                summary,
                f"Skipped ambiguous employment_relationships match ({len(matches)} existing rows) "
                f"for company_nmls_id={company_nmls_id!r}.",
                skip_table="employment_relationships",
            )
            continue

        if len(matches) == 0:
            cur.execute(
                """
                INSERT INTO employment_relationships (
                    company_id, individual_id, authorization_status, is_active, start_date, end_date
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    company_id,
                    individual_id,
                    authorization_status,
                    True if is_active is None else is_active,
                    start_date,
                    end_date,
                ),
            )
            _inc(summary, "inserted", "employment_relationships")
            continue

        row_id, existing_auth, existing_active = matches[0][0], matches[0][1], matches[0][2]
        merged_auth = authorization_status if authorization_status is not None else existing_auth
        merged_active = is_active if is_active is not None else existing_active
        if (merged_auth, merged_active) == (existing_auth, existing_active):
            _inc(summary, "unchanged", "employment_relationships")
            continue

        cur.execute(
            """
            UPDATE employment_relationships
            SET authorization_status = COALESCE(%s, authorization_status),
                is_active = COALESCE(%s, is_active)
            WHERE id = %s
            """,
            (authorization_status, is_active, row_id),
        )
        _inc(summary, "updated", "employment_relationships")


def _persist_company(cur: Any, record: dict[str, Any], summary: dict[str, Any]) -> None:
    nmls_id = summary["nmls_id"]
    comp = record.get("company") or {}
    if not isinstance(comp, dict):
        raise PersistenceError(f"Invalid 'company' payload for NMLS ID {nmls_id}")

    legal_name = _clean_str(comp.get("legal_name"))
    if not legal_name:
        raise PersistenceError(f"Company record {nmls_id} is missing required legal_name")

    try:
        sponsored_mlos = _parse_int(comp.get("sponsored_mlos"), "sponsored_mlos")
        date_formed = _parse_date(comp.get("date_formed"), "date_formed")
        has_regulatory_actions = _parse_bool(comp.get("has_regulatory_actions"), "has_regulatory_actions")
        active_branch_count = _parse_int(comp.get("active_branch_count"), "active_branch_count")
        inactive_branch_count = _parse_int(comp.get("inactive_branch_count"), "inactive_branch_count")
    except ValueError as exc:
        raise PersistenceError(f"Invalid company record {nmls_id}: {exc}") from exc

    values = (
        nmls_id,
        legal_name,
        _clean_str(comp.get("trade_name")),
        _clean_str(comp.get("phone")),
        _clean_str(comp.get("fax")),
        _clean_str(comp.get("website")),
        _clean_str(comp.get("street_address")),
        _clean_str(comp.get("mailing_address")),
        _clean_str(comp.get("toll_free_number")),
        _clean_str(comp.get("email")),
        sponsored_mlos,
        _clean_str(comp.get("fiscal_year_end")),
        _clean_str(comp.get("formed_in")),
        date_formed,
        _clean_str(comp.get("stock_symbol")),
        _clean_str(comp.get("business_structure")),
        has_regulatory_actions,
        active_branch_count,
        inactive_branch_count,
        _clean_str(comp.get("branches_url")),
    )
    company_id = _upsert_company(cur, values, summary)

    _persist_company_names(cur, company_id, record.get("names") or [], summary)
    _persist_company_licenses(cur, company_id, record.get("licenses") or [], summary)
    _persist_company_regulatory_actions(cur, company_id, record.get("regulatory_actions") or [], summary)


def _upsert_company(cur: Any, values: tuple[Any, ...], summary: dict[str, Any]) -> int:
    nmls_id = values[0]
    cur.execute(
        """
        INSERT INTO companies (
            nmls_id, legal_name, trade_name, phone, fax, website,
            street_address, mailing_address, toll_free_number, email,
            sponsored_mlos, fiscal_year_end, formed_in, date_formed,
            stock_symbol, business_structure, has_regulatory_actions,
            active_branch_count, inactive_branch_count, branches_url
        )
        VALUES (
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s,
            %s, %s, %s
        )
        ON CONFLICT (nmls_id) DO UPDATE SET
            legal_name = COALESCE(EXCLUDED.legal_name, companies.legal_name),
            trade_name = COALESCE(EXCLUDED.trade_name, companies.trade_name),
            phone = COALESCE(EXCLUDED.phone, companies.phone),
            fax = COALESCE(EXCLUDED.fax, companies.fax),
            website = COALESCE(EXCLUDED.website, companies.website),
            street_address = COALESCE(EXCLUDED.street_address, companies.street_address),
            mailing_address = COALESCE(EXCLUDED.mailing_address, companies.mailing_address),
            toll_free_number = COALESCE(EXCLUDED.toll_free_number, companies.toll_free_number),
            email = COALESCE(EXCLUDED.email, companies.email),
            sponsored_mlos = COALESCE(EXCLUDED.sponsored_mlos, companies.sponsored_mlos),
            fiscal_year_end = COALESCE(EXCLUDED.fiscal_year_end, companies.fiscal_year_end),
            formed_in = COALESCE(EXCLUDED.formed_in, companies.formed_in),
            date_formed = COALESCE(EXCLUDED.date_formed, companies.date_formed),
            stock_symbol = COALESCE(EXCLUDED.stock_symbol, companies.stock_symbol),
            business_structure = COALESCE(EXCLUDED.business_structure, companies.business_structure),
            has_regulatory_actions = COALESCE(EXCLUDED.has_regulatory_actions, companies.has_regulatory_actions),
            active_branch_count = COALESCE(EXCLUDED.active_branch_count, companies.active_branch_count),
            inactive_branch_count = COALESCE(EXCLUDED.inactive_branch_count, companies.inactive_branch_count),
            branches_url = COALESCE(EXCLUDED.branches_url, companies.branches_url)
        WHERE
            companies.legal_name IS DISTINCT FROM COALESCE(EXCLUDED.legal_name, companies.legal_name)
            OR companies.trade_name IS DISTINCT FROM COALESCE(EXCLUDED.trade_name, companies.trade_name)
            OR companies.phone IS DISTINCT FROM COALESCE(EXCLUDED.phone, companies.phone)
            OR companies.fax IS DISTINCT FROM COALESCE(EXCLUDED.fax, companies.fax)
            OR companies.website IS DISTINCT FROM COALESCE(EXCLUDED.website, companies.website)
            OR companies.street_address IS DISTINCT FROM COALESCE(EXCLUDED.street_address, companies.street_address)
            OR companies.mailing_address IS DISTINCT FROM COALESCE(EXCLUDED.mailing_address, companies.mailing_address)
            OR companies.toll_free_number IS DISTINCT FROM COALESCE(EXCLUDED.toll_free_number, companies.toll_free_number)
            OR companies.email IS DISTINCT FROM COALESCE(EXCLUDED.email, companies.email)
            OR companies.sponsored_mlos IS DISTINCT FROM COALESCE(EXCLUDED.sponsored_mlos, companies.sponsored_mlos)
            OR companies.fiscal_year_end IS DISTINCT FROM COALESCE(EXCLUDED.fiscal_year_end, companies.fiscal_year_end)
            OR companies.formed_in IS DISTINCT FROM COALESCE(EXCLUDED.formed_in, companies.formed_in)
            OR companies.date_formed IS DISTINCT FROM COALESCE(EXCLUDED.date_formed, companies.date_formed)
            OR companies.stock_symbol IS DISTINCT FROM COALESCE(EXCLUDED.stock_symbol, companies.stock_symbol)
            OR companies.business_structure IS DISTINCT FROM COALESCE(EXCLUDED.business_structure, companies.business_structure)
            OR companies.has_regulatory_actions IS DISTINCT FROM COALESCE(EXCLUDED.has_regulatory_actions, companies.has_regulatory_actions)
            OR companies.active_branch_count IS DISTINCT FROM COALESCE(EXCLUDED.active_branch_count, companies.active_branch_count)
            OR companies.inactive_branch_count IS DISTINCT FROM COALESCE(EXCLUDED.inactive_branch_count, companies.inactive_branch_count)
            OR companies.branches_url IS DISTINCT FROM COALESCE(EXCLUDED.branches_url, companies.branches_url)
        RETURNING id, (xmax = 0) AS was_inserted
        """,
        values,
    )
    row = cur.fetchone()
    if row is not None:
        company_id, was_inserted = row[0], bool(row[1])
        _inc(summary, "inserted" if was_inserted else "updated", "companies")
        return company_id

    cur.execute("SELECT id FROM companies WHERE nmls_id = %s", (nmls_id,))
    existing = cur.fetchone()
    if existing is None:
        raise PersistenceError(f"Failed to locate company row for NMLS ID {nmls_id}")
    _inc(summary, "unchanged", "companies")
    return existing[0]


def _persist_company_names(
    cur: Any,
    company_id: int,
    names: list[dict[str, Any]],
    summary: dict[str, Any],
) -> None:
    for item in names:
        name = _clean_str(item.get("name")) if isinstance(item, dict) else None
        name_type = _clean_str(item.get("name_type")) if isinstance(item, dict) else None
        if not name or not name_type:
            _warn(
                summary,
                f"Skipped company_names row missing name or name_type: {item!r}",
                skip_table="company_names",
            )
            continue
        if name_type not in COMPANY_NAME_TYPES:
            _warn(
                summary,
                f"Skipped company_names row with invalid name_type {name_type!r}: {name!r}",
                skip_table="company_names",
            )
            continue

        cur.execute(
            """
            INSERT INTO company_names (company_id, name, name_type)
            VALUES (%s, %s, %s)
            ON CONFLICT (company_id, name_type, name) DO NOTHING
            RETURNING id
            """,
            (company_id, name, name_type),
        )
        if cur.fetchone() is not None:
            _inc(summary, "inserted", "company_names")
        else:
            _inc(summary, "unchanged", "company_names")


def _upsert_regulator(
    cur: Any,
    name: str,
    home_url: str | None,
    complaint_url: str | None,
    summary: dict[str, Any],
) -> int:
    cur.execute(
        """
        INSERT INTO regulators (name, home_url, complaint_url)
        VALUES (%s, %s, %s)
        ON CONFLICT (name) DO UPDATE SET
            home_url = COALESCE(EXCLUDED.home_url, regulators.home_url),
            complaint_url = COALESCE(EXCLUDED.complaint_url, regulators.complaint_url)
        WHERE
            regulators.home_url IS DISTINCT FROM COALESCE(EXCLUDED.home_url, regulators.home_url)
            OR regulators.complaint_url IS DISTINCT FROM COALESCE(EXCLUDED.complaint_url, regulators.complaint_url)
        RETURNING id, (xmax = 0) AS was_inserted
        """,
        (name, home_url, complaint_url),
    )
    row = cur.fetchone()
    if row is not None:
        regulator_id, was_inserted = row[0], bool(row[1])
        _inc(summary, "inserted" if was_inserted else "updated", "regulators")
        return regulator_id

    cur.execute("SELECT id FROM regulators WHERE name = %s", (name,))
    existing = cur.fetchone()
    if existing is None:
        raise PersistenceError(f"Failed to locate regulator row for {name!r}")
    _inc(summary, "unchanged", "regulators")
    return existing[0]


def _upsert_resident_agent(
    cur: Any,
    agent: dict[str, Any] | None,
    summary: dict[str, Any],
) -> int | None:
    if not isinstance(agent, dict):
        return None
    values = (
        _clean_str(agent.get("company_name")),
        _clean_str(agent.get("agent_name")),
        _clean_str(agent.get("title")),
        _clean_str(agent.get("address")),
        _clean_str(agent.get("phone")),
        _clean_str(agent.get("fax")),
    )
    if all(v is None for v in values):
        return None

    cur.execute(
        """
        INSERT INTO resident_agents (company_name, agent_name, title, address, phone, fax)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (
            COALESCE(company_name, ''),
            COALESCE(agent_name, ''),
            COALESCE(title, ''),
            COALESCE(address, ''),
            COALESCE(phone, ''),
            COALESCE(fax, '')
        ) DO NOTHING
        RETURNING id
        """,
        values,
    )
    row = cur.fetchone()
    if row is not None:
        _inc(summary, "inserted", "resident_agents")
        return row[0]

    cur.execute(
        """
        SELECT id
        FROM resident_agents
        WHERE COALESCE(company_name, '') = COALESCE(%s::text, '')
          AND COALESCE(agent_name, '') = COALESCE(%s::text, '')
          AND COALESCE(title, '') = COALESCE(%s::text, '')
          AND COALESCE(address, '') = COALESCE(%s::text, '')
          AND COALESCE(phone, '') = COALESCE(%s::text, '')
          AND COALESCE(fax, '') = COALESCE(%s::text, '')
        """,
        values,
    )
    existing = cur.fetchone()
    if existing is None:
        raise PersistenceError("Failed to locate resident_agents row after conflict")
    _inc(summary, "unchanged", "resident_agents")
    return existing[0]


def _persist_company_licenses(
    cur: Any,
    company_id: int,
    licenses: list[dict[str, Any]],
    summary: dict[str, Any],
) -> None:
    for item in licenses:
        if not isinstance(item, dict):
            _warn(summary, f"Skipped malformed company_licenses row: {item!r}", skip_table="company_licenses")
            continue

        regulator = item.get("regulator") if isinstance(item.get("regulator"), dict) else {}
        regulator_name = _clean_str(regulator.get("name"))
        license_name = _clean_str(item.get("license_name"))
        try:
            record_id = _parse_int(item.get("nmls_license_record_id"), "nmls_license_record_id")
            authorized = _parse_bool(item.get("authorized_to_conduct_business"), "authorized_to_conduct_business")
            is_active = _parse_bool(item.get("is_active"), "is_active")
            original_issue_date = _parse_date(item.get("original_issue_date"), "original_issue_date")
            status_date = _parse_date(item.get("status_date"), "status_date")
            renewed_through = _parse_int(item.get("renewed_through"), "renewed_through")
        except ValueError as exc:
            _warn(
                summary,
                f"Skipped company_licenses row ({license_name or regulator_name!r}): {exc}",
                skip_table="company_licenses",
            )
            continue

        missing = []
        if record_id is None:
            missing.append("nmls_license_record_id")
        if not regulator_name:
            missing.append("regulator.name")
        if not license_name:
            missing.append("license_name")
        if authorized is None:
            missing.append("authorized_to_conduct_business")
        if is_active is None:
            missing.append("is_active")
        if missing:
            _warn(
                summary,
                f"Skipped company_licenses row ({license_name or regulator_name!r}) "
                f"missing required field(s): {', '.join(missing)}.",
                skip_table="company_licenses",
            )
            continue

        if renewed_through is not None and not (_SMALLINT_MIN <= renewed_through <= _SMALLINT_MAX):
            _warn(
                summary,
                f"Skipped company_licenses row {record_id}: renewed_through {renewed_through} out of SMALLINT range.",
                skip_table="company_licenses",
            )
            continue

        regulator_id = _upsert_regulator(
            cur,
            regulator_name,
            _clean_str(regulator.get("home_url")),
            _clean_str(regulator.get("complaint_url")),
            summary,
        )
        resident_agent_id = _upsert_resident_agent(cur, item.get("resident_agent"), summary)

        license_number = _clean_str(item.get("license_number"))
        license_status = _clean_str(item.get("license_status"))

        cur.execute(
            """
            INSERT INTO company_licenses (
                company_id, nmls_license_record_id, regulator_id, resident_agent_id,
                license_name, license_number, authorized_to_conduct_business, is_active,
                original_issue_date, license_status, status_date, renewed_through
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (nmls_license_record_id) DO UPDATE SET
                company_id = COALESCE(EXCLUDED.company_id, company_licenses.company_id),
                regulator_id = COALESCE(EXCLUDED.regulator_id, company_licenses.regulator_id),
                resident_agent_id = COALESCE(EXCLUDED.resident_agent_id, company_licenses.resident_agent_id),
                license_name = COALESCE(EXCLUDED.license_name, company_licenses.license_name),
                license_number = COALESCE(EXCLUDED.license_number, company_licenses.license_number),
                authorized_to_conduct_business = COALESCE(
                    EXCLUDED.authorized_to_conduct_business,
                    company_licenses.authorized_to_conduct_business
                ),
                is_active = COALESCE(EXCLUDED.is_active, company_licenses.is_active),
                original_issue_date = COALESCE(EXCLUDED.original_issue_date, company_licenses.original_issue_date),
                license_status = COALESCE(EXCLUDED.license_status, company_licenses.license_status),
                status_date = COALESCE(EXCLUDED.status_date, company_licenses.status_date),
                renewed_through = COALESCE(EXCLUDED.renewed_through, company_licenses.renewed_through)
            WHERE
                company_licenses.company_id IS DISTINCT FROM COALESCE(EXCLUDED.company_id, company_licenses.company_id)
                OR company_licenses.regulator_id IS DISTINCT FROM COALESCE(EXCLUDED.regulator_id, company_licenses.regulator_id)
                OR company_licenses.resident_agent_id IS DISTINCT FROM COALESCE(EXCLUDED.resident_agent_id, company_licenses.resident_agent_id)
                OR company_licenses.license_name IS DISTINCT FROM COALESCE(EXCLUDED.license_name, company_licenses.license_name)
                OR company_licenses.license_number IS DISTINCT FROM COALESCE(EXCLUDED.license_number, company_licenses.license_number)
                OR company_licenses.authorized_to_conduct_business IS DISTINCT FROM COALESCE(
                    EXCLUDED.authorized_to_conduct_business,
                    company_licenses.authorized_to_conduct_business
                )
                OR company_licenses.is_active IS DISTINCT FROM COALESCE(EXCLUDED.is_active, company_licenses.is_active)
                OR company_licenses.original_issue_date IS DISTINCT FROM COALESCE(EXCLUDED.original_issue_date, company_licenses.original_issue_date)
                OR company_licenses.license_status IS DISTINCT FROM COALESCE(EXCLUDED.license_status, company_licenses.license_status)
                OR company_licenses.status_date IS DISTINCT FROM COALESCE(EXCLUDED.status_date, company_licenses.status_date)
                OR company_licenses.renewed_through IS DISTINCT FROM COALESCE(EXCLUDED.renewed_through, company_licenses.renewed_through)
            RETURNING id, (xmax = 0) AS was_inserted
            """,
            (
                company_id,
                record_id,
                regulator_id,
                resident_agent_id,
                license_name,
                license_number,
                authorized,
                is_active,
                original_issue_date,
                license_status,
                status_date,
                renewed_through,
            ),
        )
        row = cur.fetchone()
        if row is not None:
            company_license_id, was_inserted = row[0], bool(row[1])
            _inc(summary, "inserted" if was_inserted else "updated", "company_licenses")
        else:
            cur.execute(
                "SELECT id FROM company_licenses WHERE nmls_license_record_id = %s",
                (record_id,),
            )
            existing = cur.fetchone()
            if existing is None:
                raise PersistenceError(f"Failed to locate company_licenses row for record {record_id}")
            company_license_id = existing[0]
            _inc(summary, "unchanged", "company_licenses")

        _persist_company_license_trade_names(
            cur, company_license_id, item.get("trade_names") or [], summary
        )
        _persist_company_license_status_history(
            cur, company_license_id, item.get("status_history") or [], summary
        )


def _persist_company_license_trade_names(
    cur: Any,
    company_license_id: int,
    trade_names: list[Any],
    summary: dict[str, Any],
) -> None:
    for raw_name in trade_names:
        trade_name = _clean_str(raw_name)
        if not trade_name:
            _warn(
                summary,
                f"Skipped empty company_license_trade_names entry on license {company_license_id}.",
                skip_table="company_license_trade_names",
            )
            continue
        cur.execute(
            """
            INSERT INTO company_license_trade_names (company_license_id, trade_name)
            VALUES (%s, %s)
            ON CONFLICT (company_license_id, trade_name) DO NOTHING
            RETURNING id
            """,
            (company_license_id, trade_name),
        )
        if cur.fetchone() is not None:
            _inc(summary, "inserted", "company_license_trade_names")
        else:
            _inc(summary, "unchanged", "company_license_trade_names")


def _persist_company_license_status_history(
    cur: Any,
    company_license_id: int,
    history: list[dict[str, Any]],
    summary: dict[str, Any],
) -> None:
    for item in history:
        if not isinstance(item, dict):
            _warn(
                summary,
                f"Skipped malformed company_license_status_history row on license {company_license_id}: {item!r}",
                skip_table="company_license_status_history",
            )
            continue
        try:
            start_date = _parse_date(item.get("start_date"), "start_date")
            end_date = _parse_date(item.get("end_date"), "end_date")
            authorized = _parse_bool(item.get("authorized_to_conduct_business"), "authorized_to_conduct_business")
        except ValueError as exc:
            _warn(
                summary,
                f"Skipped company_license_status_history row on license {company_license_id}: {exc}",
                skip_table="company_license_status_history",
            )
            continue

        if start_date is None or authorized is None:
            _warn(
                summary,
                f"Skipped company_license_status_history row on license {company_license_id} "
                "missing required start_date or authorized_to_conduct_business.",
                skip_table="company_license_status_history",
            )
            continue

        date_err = _check_date_order(start_date, end_date, "start_date", "end_date")
        if date_err:
            _warn(
                summary,
                f"Skipped company_license_status_history row on license {company_license_id}: {date_err}",
                skip_table="company_license_status_history",
            )
            continue

        end_status_label = _clean_str(item.get("end_status_label"))
        cur.execute(
            """
            INSERT INTO company_license_status_history (
                company_license_id, start_date, end_date, end_status_label, authorized_to_conduct_business
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (company_license_id, start_date, authorized_to_conduct_business) DO UPDATE SET
                end_date = COALESCE(EXCLUDED.end_date, company_license_status_history.end_date),
                end_status_label = COALESCE(
                    EXCLUDED.end_status_label,
                    company_license_status_history.end_status_label
                )
            WHERE
                company_license_status_history.end_date IS DISTINCT FROM COALESCE(
                    EXCLUDED.end_date,
                    company_license_status_history.end_date
                )
                OR company_license_status_history.end_status_label IS DISTINCT FROM COALESCE(
                    EXCLUDED.end_status_label,
                    company_license_status_history.end_status_label
                )
            RETURNING id, (xmax = 0) AS was_inserted
            """,
            (company_license_id, start_date, end_date, end_status_label, authorized),
        )
        row = cur.fetchone()
        if row is not None:
            _inc(summary, "inserted" if bool(row[1]) else "updated", "company_license_status_history")
        else:
            _inc(summary, "unchanged", "company_license_status_history")


def _persist_company_regulatory_actions(
    cur: Any,
    company_id: int,
    actions: list[dict[str, Any]],
    summary: dict[str, Any],
) -> None:
    for item in actions:
        if not isinstance(item, dict):
            _warn(
                summary,
                f"Skipped malformed company_regulatory_actions row: {item!r}",
                skip_table="company_regulatory_actions",
            )
            continue

        regulator_name = _clean_str(item.get("regulator_name"))
        action_type = _clean_str(item.get("action_type"))
        if not regulator_name or not action_type:
            _warn(
                summary,
                "Skipped company_regulatory_actions row missing required regulator_name or "
                f"action_type: {item!r}",
                skip_table="company_regulatory_actions",
            )
            continue

        try:
            action_date = _parse_date(item.get("action_date"), "action_date")
        except ValueError as exc:
            _warn(
                summary,
                f"Skipped company_regulatory_actions row for {regulator_name!r}: {exc}",
                skip_table="company_regulatory_actions",
            )
            continue

        regulator_url = _clean_str(item.get("regulator_url"))
        multi_state_action_id = _clean_str(item.get("multi_state_action_id"))
        docket_number = _clean_str(item.get("docket_number"))
        document_title = _clean_str(item.get("document_title"))
        document_url = _clean_str(item.get("document_url"))

        cur.execute(
            """
            INSERT INTO company_regulatory_actions (
                company_id, regulator_name, regulator_url, action_type,
                action_date, multi_state_action_id, docket_number,
                document_title, document_url
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (
                company_id,
                regulator_name,
                action_type,
                COALESCE(action_date, DATE '0001-01-01'),
                COALESCE(docket_number, '')
            ) DO UPDATE SET
                regulator_url = COALESCE(EXCLUDED.regulator_url, company_regulatory_actions.regulator_url),
                multi_state_action_id = COALESCE(
                    EXCLUDED.multi_state_action_id,
                    company_regulatory_actions.multi_state_action_id
                ),
                document_title = COALESCE(EXCLUDED.document_title, company_regulatory_actions.document_title),
                document_url = COALESCE(EXCLUDED.document_url, company_regulatory_actions.document_url)
            WHERE
                company_regulatory_actions.regulator_url IS DISTINCT FROM COALESCE(
                    EXCLUDED.regulator_url,
                    company_regulatory_actions.regulator_url
                )
                OR company_regulatory_actions.multi_state_action_id IS DISTINCT FROM COALESCE(
                    EXCLUDED.multi_state_action_id,
                    company_regulatory_actions.multi_state_action_id
                )
                OR company_regulatory_actions.document_title IS DISTINCT FROM COALESCE(
                    EXCLUDED.document_title,
                    company_regulatory_actions.document_title
                )
                OR company_regulatory_actions.document_url IS DISTINCT FROM COALESCE(
                    EXCLUDED.document_url,
                    company_regulatory_actions.document_url
                )
            RETURNING id, (xmax = 0) AS was_inserted
            """,
            (
                company_id,
                regulator_name,
                regulator_url,
                action_type,
                action_date,
                multi_state_action_id,
                docket_number,
                document_title,
                document_url,
            ),
        )
        row = cur.fetchone()
        if row is not None:
            _inc(summary, "inserted" if bool(row[1]) else "updated", "company_regulatory_actions")
        else:
            _inc(summary, "unchanged", "company_regulatory_actions")


def _persist_with_connection(conn: Any, record: dict[str, Any], summary: dict[str, Any], database_url: str | None) -> dict[str, Any]:
    try:
        check_schema_compatibility(conn)
        with conn.transaction():
            with conn.cursor() as cur:
                if summary["entity_type"] == "INDIVIDUAL":
                    _persist_individual(cur, record, summary)
                else:
                    _persist_company(cur, record, summary)
    except PersistenceError:
        raise
    except Exception as exc:
        raise PersistenceError(_redact_error(exc, database_url)) from None
    return summary


def persist_entity(
    record: dict[str, Any],
    *,
    database_url: str | None = None,
    connection: Any = None,
) -> dict[str, Any]:
    """Persist one parsed INDIVIDUAL or COMPANY entity record transactionally.

    Returns a structured summary dictionary with counts for ``inserted``,
    ``updated``, ``unchanged``, ``skipped``, and any ``warnings``.
    """
    if not isinstance(record, dict):
        raise PersistenceError("Entity record must be a dictionary.")

    entity_type = _clean_str(record.get("entity_type"))
    nmls_id = _clean_str(record.get("nmls_id"))
    if entity_type not in ("INDIVIDUAL", "COMPANY"):
        raise PersistenceError(f"Unsupported entity_type: {record.get('entity_type')!r}")
    if not nmls_id:
        raise PersistenceError(f"Entity record ({entity_type}) is missing required nmls_id.")

    summary = _new_summary(entity_type, nmls_id)

    if connection is not None:
        return _persist_with_connection(connection, record, summary, database_url)

    resolved_url = _load_database_url(database_url)
    try:
        import psycopg

        with psycopg.connect(resolved_url) as conn:
            return _persist_with_connection(conn, record, summary, resolved_url)
    except PersistenceError:
        raise
    except Exception as exc:
        raise PersistenceError(_redact_error(exc, resolved_url)) from None
