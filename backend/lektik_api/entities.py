from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from lektik_api.authorization import AuthenticatedUser, require_roles
from lektik_api.database import get_db_pool
from lektik_api.schemas import (
    APIErrorResponse,
    CompanyProfileResponse,
    EntityDirectoryResponse,
    IndividualProfileResponse,
)

router = APIRouter(prefix="/api", tags=["entities"])
MAX_DATABASE_ID = 9_223_372_036_854_775_807
AUTHORIZATION_RESPONSES = {
    401: {"model": APIErrorResponse, "description": "Authentication required"},
    403: {"model": APIErrorResponse, "description": "Forbidden"},
}
NOT_FOUND_RESPONSE = {
    404: {"model": APIErrorResponse, "description": "Entity not found"},
}


def _positive_id(value: str) -> int | None:
    if not value.isascii() or not value.isdecimal():
        return None

    entity_id = int(value)
    if entity_id < 1 or entity_id > MAX_DATABASE_ID:
        return None
    return entity_id


def _fetch_all(
    connection: Any,
    query: str,
    parameters: tuple[Any, ...] = (),
) -> list[dict[str, Any]]:
    with connection.cursor(row_factory=dict_row) as cursor:
        return cursor.execute(query, parameters).fetchall()


def _fetch_one(
    connection: Any,
    query: str,
    parameters: tuple[Any, ...] = (),
) -> dict[str, Any] | None:
    with connection.cursor(row_factory=dict_row) as cursor:
        return cursor.execute(query, parameters).fetchone()


@router.get(
    "/entities",
    response_model=EntityDirectoryResponse,
    responses=AUTHORIZATION_RESPONSES,
)
def list_entities(
    user: AuthenticatedUser = Depends(
        require_roles("admin", "general", "individual", "company")
    ),
    pool: ConnectionPool = Depends(get_db_pool),
) -> dict[str, list[dict[str, Any]]]:
    show_individuals = user.role in {"admin", "general", "individual"}
    show_companies = user.role in {"admin", "general", "company"}

    with pool.connection() as connection:
        individuals = (
            _fetch_all(
                connection,
                """
                SELECT id, nmls_id,
                       COALESCE(
                           NULLIF(
                               concat_ws(
                                   ' ',
                                   NULLIF(btrim(first_name), ''),
                                   NULLIF(btrim(middle_name), ''),
                                   NULLIF(btrim(last_name), '')
                               ),
                               ''
                           ),
                           'Unnamed individual'
                       ) AS display_name
                FROM individuals
                ORDER BY last_name NULLS LAST, first_name NULLS LAST, id
                """,
            )
            if show_individuals
            else []
        )
        companies = (
            _fetch_all(
                connection,
                """
                SELECT id, nmls_id, legal_name
                FROM companies
                ORDER BY legal_name, id
                """,
            )
            if show_companies
            else []
        )

    return {"individuals": individuals, "companies": companies}


@router.get(
    "/individuals/{entity_id}",
    response_model=IndividualProfileResponse,
    response_model_exclude_unset=True,
    response_model_exclude_none=True,
    responses={**AUTHORIZATION_RESPONSES, **NOT_FOUND_RESPONSE},
)
def get_individual(
    entity_id: str,
    user: AuthenticatedUser = Depends(
        require_roles("admin", "general", "individual")
    ),
    pool: ConnectionPool = Depends(get_db_pool),
) -> dict[str, Any]:
    parsed_id = _positive_id(entity_id)
    if parsed_id is None:
        raise HTTPException(status_code=404, detail="Not found")

    is_admin = user.role == "admin"
    individual_query = (
        """
        SELECT *,
               NULLIF(
                   concat_ws(
                       ' ',
                       NULLIF(btrim(first_name), ''),
                       NULLIF(btrim(middle_name), ''),
                       NULLIF(btrim(last_name), '')
                   ),
                   ''
               ) AS display_name
        FROM individuals
        WHERE id = %s
        """
        if is_admin
        else """
            SELECT nmls_id, first_name, middle_name, last_name,
                   phone, fax, other_names,
                   prior_other_names, prior_legal_names,
                   NULLIF(
                       concat_ws(
                           ' ',
                           NULLIF(btrim(first_name), ''),
                           NULLIF(btrim(middle_name), ''),
                           NULLIF(btrim(last_name), '')
                       ),
                       ''
                   ) AS display_name
            FROM individuals
            WHERE id = %s
        """
    )
    with pool.connection() as connection:
        individual = _fetch_one(connection, individual_query, (parsed_id,))
        if individual is None:
            raise HTTPException(status_code=404, detail="Not found")

        regulatory_actions = _fetch_all(
            connection,
            """
            SELECT action_source, authority_type, action_type,
                   issue_date, summary, source_url
            FROM individual_regulatory_actions
            WHERE individual_id = %s
            ORDER BY issue_date NULLS LAST, id
            """,
            (parsed_id,),
        )
        related: dict[str, list[dict[str, Any]]] = {}
        if is_admin:
            related = {
                "names": _fetch_all(
                    connection,
                    """
                    SELECT * FROM individual_names
                    WHERE individual_id = %s
                    ORDER BY name_type, name, id
                    """,
                    (parsed_id,),
                ),
                "licenses": _fetch_all(
                    connection,
                    """
                    SELECT * FROM individual_licenses
                    WHERE individual_id = %s
                    ORDER BY
                        CASE
                            WHEN lower(license_status) IN ('approved', 'active')
                                THEN 0
                            ELSE 1
                        END,
                        GREATEST(original_issue_date, expiration_date)
                            DESC NULLS LAST,
                        id
                    """,
                    (parsed_id,),
                ),
                "employment_relationships": _fetch_all(
                    connection,
                    """
                    SELECT er.*, c.nmls_id AS company_nmls_id,
                           c.legal_name AS company_legal_name
                    FROM employment_relationships er
                    JOIN companies c ON c.id = er.company_id
                    WHERE er.individual_id = %s
                    ORDER BY er.start_date NULLS LAST, er.id
                    """,
                    (parsed_id,),
                ),
            }

    return {
        "individual": individual,
        "regulatory_actions": regulatory_actions,
        "related": related,
    }


@router.get(
    "/companies/{entity_id}",
    response_model=CompanyProfileResponse,
    response_model_exclude_unset=True,
    response_model_exclude_none=True,
    responses={**AUTHORIZATION_RESPONSES, **NOT_FOUND_RESPONSE},
)
def get_company(
    entity_id: str,
    user: AuthenticatedUser = Depends(
        require_roles("admin", "general", "company")
    ),
    pool: ConnectionPool = Depends(get_db_pool),
) -> dict[str, Any]:
    parsed_id = _positive_id(entity_id)
    if parsed_id is None:
        raise HTTPException(status_code=404, detail="Not found")

    is_admin = user.role == "admin"
    company_query = (
        "SELECT * FROM companies WHERE id = %s"
        if is_admin
        else """
            SELECT nmls_id, legal_name, street_address, mailing_address, phone,
                   toll_free_number, fax, website, email
            FROM companies
            WHERE id = %s
        """
    )
    with pool.connection() as connection:
        company = _fetch_one(connection, company_query, (parsed_id,))
        if company is None:
            raise HTTPException(status_code=404, detail="Not found")
        company["display_name"] = company["legal_name"]

        related: dict[str, list[dict[str, Any]]] = {}
        if is_admin:
            related = {
                "names": _fetch_all(
                    connection,
                    """
                    SELECT * FROM company_names
                    WHERE company_id = %s
                    ORDER BY name_type, name, id
                    """,
                    (parsed_id,),
                ),
                "licenses": _fetch_all(
                    connection,
                    """
                    SELECT cl.*, r.name AS regulator_name,
                           r.home_url AS regulator_home_url,
                           r.complaint_url AS regulator_complaint_url,
                           ra.company_name AS agent_company_name,
                           ra.agent_name, ra.title AS agent_title,
                           ra.address AS agent_address, ra.phone AS agent_phone,
                           ra.fax AS agent_fax
                    FROM company_licenses cl
                    JOIN regulators r ON r.id = cl.regulator_id
                    LEFT JOIN resident_agents ra ON ra.id = cl.resident_agent_id
                    WHERE cl.company_id = %s
                    ORDER BY cl.is_active DESC,
                             GREATEST(cl.status_date, cl.original_issue_date)
                                 DESC NULLS LAST,
                             cl.id
                    """,
                    (parsed_id,),
                ),
                "license_trade_names": _fetch_all(
                    connection,
                    """
                    SELECT cltn.*, cl.license_name, cl.license_number,
                           cl.nmls_license_record_id
                    FROM company_license_trade_names cltn
                    JOIN company_licenses cl
                      ON cl.id = cltn.company_license_id
                    WHERE cl.company_id = %s
                    ORDER BY cl.id, cltn.trade_name
                    """,
                    (parsed_id,),
                ),
                "license_status_history": _fetch_all(
                    connection,
                    """
                    SELECT clsh.*, cl.license_name, cl.license_number,
                           cl.nmls_license_record_id
                    FROM company_license_status_history clsh
                    JOIN company_licenses cl
                      ON cl.id = clsh.company_license_id
                    WHERE cl.company_id = %s
                    ORDER BY cl.id, clsh.start_date
                    """,
                    (parsed_id,),
                ),
                "regulatory_actions": _fetch_all(
                    connection,
                    """
                    SELECT * FROM company_regulatory_actions
                    WHERE company_id = %s
                    ORDER BY action_date NULLS LAST, id
                    """,
                    (parsed_id,),
                ),
                "employment_relationships": _fetch_all(
                    connection,
                    """
                    SELECT er.*, i.nmls_id AS individual_nmls_id,
                           concat_ws(
                               ' ',
                               NULLIF(btrim(i.first_name), ''),
                               NULLIF(btrim(i.middle_name), ''),
                               NULLIF(btrim(i.last_name), '')
                           ) AS individual_name
                    FROM employment_relationships er
                    JOIN individuals i ON i.id = er.individual_id
                    WHERE er.company_id = %s
                    ORDER BY er.start_date NULLS LAST, er.id
                    """,
                    (parsed_id,),
                ),
            }

    return {"company": company, "related": related}
