from django.db import connection


def _fetch_all(query, parameters=()):
    with connection.cursor() as cursor:
        cursor.execute(query, parameters)
        column_names = [column[0] for column in cursor.description]
        return [
            dict(zip(column_names, row))
            for row in cursor.fetchall()
        ]


def _fetch_one(query, parameters=()):
    with connection.cursor() as cursor:
        cursor.execute(query, parameters)
        row = cursor.fetchone()
        if row is None:
            return None
        column_names = [column[0] for column in cursor.description]
        return dict(zip(column_names, row))


def list_individuals():
    return _fetch_all(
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
        """
    )


def list_companies():
    return _fetch_all(
        """
        SELECT id, nmls_id, legal_name
        FROM companies
        ORDER BY legal_name, id
        """
    )


def get_individual_profile(entity_id, is_admin):
    profile_fields = (
        """
        id, nmls_id, first_name, middle_name, last_name, other_names,
        prior_other_names, prior_legal_names, phone, fax, created_at
        """
        if is_admin
        else """
        nmls_id, first_name, middle_name, last_name, phone, fax, other_names,
        prior_other_names, prior_legal_names
        """
    )
    individual = _fetch_one(
        f"""
        SELECT {profile_fields},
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
        """,
        (entity_id,),
    )
    if individual is None:
        return None

    regulatory_actions = _fetch_all(
        """
        SELECT id, action_source, authority_type, action_type,
               issue_date, summary, source_url, created_at
        FROM individual_regulatory_actions
        WHERE individual_id = %s
        ORDER BY issue_date NULLS LAST, id
        """,
        (entity_id,),
    )
    related = {}
    if is_admin:
        related = {
            "names": _fetch_all(
                """
                SELECT id, name, name_type, created_at
                FROM individual_names
                WHERE individual_id = %s
                ORDER BY name_type, name, id
                """,
                (entity_id,),
            ),
            "licenses": _fetch_all(
                """
                SELECT id, regulator_name, license_type, license_status,
                       license_number, original_issue_date, expiration_date,
                       created_at
                FROM individual_licenses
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
                (entity_id,),
            ),
            "employment_relationships": _fetch_all(
                """
                SELECT er.id, er.company_id, er.individual_id,
                       er.authorization_status, er.is_active, er.start_date,
                       er.end_date, er.created_at,
                       c.nmls_id AS company_nmls_id,
                       c.legal_name AS company_legal_name
                FROM employment_relationships er
                JOIN companies c ON c.id = er.company_id
                WHERE er.individual_id = %s
                ORDER BY er.start_date NULLS LAST, er.id
                """,
                (entity_id,),
            ),
        }

    return {
        "individual": individual,
        "regulatory_actions": regulatory_actions,
        "related": related,
    }


def get_company_profile(entity_id, is_admin):
    profile_fields = (
        """
        id, nmls_id, legal_name, trade_name, phone, fax, website,
        created_at, street_address, mailing_address, toll_free_number, email,
        sponsored_mlos, fiscal_year_end, formed_in, date_formed, stock_symbol,
        business_structure, has_regulatory_actions, active_branch_count,
        inactive_branch_count, branches_url
        """
        if is_admin
        else """
        nmls_id, legal_name, street_address, mailing_address, phone,
        toll_free_number, fax, website, email
        """
    )
    company = _fetch_one(
        f"""
        SELECT {profile_fields}, legal_name AS display_name
        FROM companies
        WHERE id = %s
        """,
        (entity_id,),
    )
    if company is None:
        return None

    related = {}
    if is_admin:
        related = {
            "names": _fetch_all(
                """
                SELECT id, name, name_type, created_at
                FROM company_names
                WHERE company_id = %s
                ORDER BY name_type, name, id
                """,
                (entity_id,),
            ),
            "licenses": _fetch_all(
                """
                SELECT cl.id, cl.company_id, cl.nmls_license_record_id,
                       cl.regulator_id, cl.resident_agent_id, cl.license_name,
                       cl.license_number, cl.authorized_to_conduct_business,
                       cl.is_active, cl.original_issue_date, cl.license_status,
                       cl.status_date, cl.renewed_through, cl.created_at,
                       r.name AS regulator_name, r.home_url AS regulator_home_url,
                       r.complaint_url AS regulator_complaint_url,
                       ra.company_name AS agent_company_name, ra.agent_name,
                       ra.title AS agent_title, ra.address AS agent_address,
                       ra.phone AS agent_phone, ra.fax AS agent_fax
                FROM company_licenses cl
                JOIN regulators r ON r.id = cl.regulator_id
                LEFT JOIN resident_agents ra ON ra.id = cl.resident_agent_id
                WHERE cl.company_id = %s
                ORDER BY cl.is_active DESC,
                         GREATEST(cl.status_date, cl.original_issue_date)
                             DESC NULLS LAST,
                         cl.id
                """,
                (entity_id,),
            ),
            "license_trade_names": _fetch_all(
                """
                SELECT cltn.id, cltn.company_license_id, cltn.trade_name,
                       cl.license_name, cl.license_number,
                       cl.nmls_license_record_id
                FROM company_license_trade_names cltn
                JOIN company_licenses cl
                  ON cl.id = cltn.company_license_id
                WHERE cl.company_id = %s
                ORDER BY cl.id, cltn.trade_name
                """,
                (entity_id,),
            ),
            "license_status_history": _fetch_all(
                """
                SELECT clsh.id, clsh.company_license_id, clsh.start_date,
                       clsh.end_date, clsh.end_status_label,
                       clsh.authorized_to_conduct_business, cl.license_name,
                       cl.license_number, cl.nmls_license_record_id
                FROM company_license_status_history clsh
                JOIN company_licenses cl
                  ON cl.id = clsh.company_license_id
                WHERE cl.company_id = %s
                ORDER BY cl.id, clsh.start_date
                """,
                (entity_id,),
            ),
            "regulatory_actions": _fetch_all(
                """
                SELECT id, company_id, regulator_name, regulator_url,
                       action_type, action_date, multi_state_action_id,
                       docket_number, document_title, document_url, created_at
                FROM company_regulatory_actions
                WHERE company_id = %s
                ORDER BY action_date NULLS LAST, id
                """,
                (entity_id,),
            ),
            "employment_relationships": _fetch_all(
                """
                SELECT er.id, er.company_id, er.individual_id,
                       er.authorization_status, er.is_active, er.start_date,
                       er.end_date, er.created_at,
                       i.nmls_id AS individual_nmls_id,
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
                (entity_id,),
            ),
        }

    return {"company": company, "related": related}
