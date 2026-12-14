from uuid import uuid4

from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from lektik_api.authorization import AuthenticatedUser, get_authenticated_user
from lektik_api.main import create_app


def _client_for_role(pool: ConnectionPool, role: str) -> TestClient:
    app = create_app(pool=pool)
    app.dependency_overrides[get_authenticated_user] = lambda: AuthenticatedUser(
        id=1,
        username="entity-test",
        role=role,
    )
    return TestClient(app)


def test_entity_lists_profiles_and_role_filtered_projections(
    database_pool: ConnectionPool,
) -> None:
    suffix = uuid4().hex
    individual_nmls_id = f"API_INDIVIDUAL_{suffix}"
    company_nmls_id = f"API_COMPANY_{suffix}"
    private_company_value = f"COMPANY_PRIVATE_{suffix}"
    private_individual_value = "2001-02-03 04:05:06+00"

    with database_pool.connection() as connection:
        individual_id = connection.execute(
            """
            INSERT INTO individuals (
                nmls_id, first_name, middle_name, last_name,
                phone, fax, other_names, prior_other_names,
                prior_legal_names, created_at
            )
            VALUES (%s, 'Ada', 'M', 'Lovelace', '555-0101', '555-0102',
                    'Other names', 'Prior other names', 'Prior legal names', %s)
            RETURNING id
            """,
            (individual_nmls_id, private_individual_value),
        ).fetchone()[0]
        company_id = connection.execute(
            """
            INSERT INTO companies (
                nmls_id, legal_name, trade_name, street_address,
                mailing_address, phone, toll_free_number, fax, website, email,
                sponsored_mlos
            )
            VALUES (%s, 'API Test Company', %s, '1 Main St', 'PO Box 1',
                    '555-0201', '800-555-0201', '555-0202',
                    'https://api.example.test', 'api@example.test', 42)
            RETURNING id
            """,
            (company_nmls_id, private_company_value),
        ).fetchone()[0]

    try:
        for role, expect_individuals, expect_companies in (
            ("admin", True, True),
            ("general", True, True),
            ("individual", True, False),
            ("company", False, True),
        ):
            with _client_for_role(database_pool, role) as client:
                response = client.get("/api/entities")

            assert response.status_code == 200
            entities = response.json()
            individual_ids = {
                row["nmls_id"] for row in entities["individuals"]
            }
            company_ids = {row["nmls_id"] for row in entities["companies"]}
            assert (individual_nmls_id in individual_ids) is expect_individuals
            assert (company_nmls_id in company_ids) is expect_companies
            if not expect_individuals:
                assert entities["individuals"] == []
            if not expect_companies:
                assert entities["companies"] == []

        with _client_for_role(database_pool, "general") as client:
            individual_response = client.get(
                f"/api/individuals/{individual_id}"
            )
            company_response = client.get(f"/api/companies/{company_id}")

        assert individual_response.status_code == 200
        individual = individual_response.json()["individual"]
        assert individual["nmls_id"] == individual_nmls_id
        assert individual["first_name"] == "Ada"
        assert "created_at" not in individual
        assert private_individual_value not in str(individual_response.json())
        assert individual_response.json()["related"] == {}

        assert company_response.status_code == 200
        company = company_response.json()["company"]
        assert company["nmls_id"] == company_nmls_id
        assert company["legal_name"] == "API Test Company"
        assert company["street_address"] == "1 Main St"
        assert "trade_name" not in company
        assert "sponsored_mlos" not in company
        assert private_company_value not in str(company_response.json())
        assert company_response.json()["related"] == {}

        with _client_for_role(database_pool, "individual") as client:
            assert client.get(
                f"/api/companies/{company_id}"
            ).status_code == 403
            assert client.get("/api/individuals/9223372036854775807").status_code == 404
            assert client.get("/api/individuals/not-an-id").status_code == 404
        with _client_for_role(database_pool, "company") as client:
            assert client.get(
                f"/api/individuals/{individual_id}"
            ).status_code == 403
    finally:
        with database_pool.connection() as connection:
            connection.execute(
                "DELETE FROM individuals WHERE id = %s",
                (individual_id,),
            )
            connection.execute(
                "DELETE FROM companies WHERE id = %s",
                (company_id,),
            )


def test_admin_profile_related_data_and_openapi_contract(
    database_pool: ConnectionPool,
) -> None:
    suffix = uuid4().hex
    individual_nmls_id = f"AI_{suffix}"
    company_nmls_id = f"AC_{suffix}"
    regulator_name = f"API_REGULATOR_{suffix}"
    license_record_id = 900_000_000_000 + int(suffix[:8], 16)

    with database_pool.connection() as connection:
        individual_id = connection.execute(
            """
            INSERT INTO individuals (nmls_id, first_name, middle_name, last_name)
            VALUES (%s, 'Grace', 'B', 'Hopper')
            RETURNING id
            """,
            (individual_nmls_id,),
        ).fetchone()[0]
        company_id = connection.execute(
            """
            INSERT INTO companies (
                nmls_id, legal_name, active_branch_count,
                inactive_branch_count, branches_url
            )
            VALUES (%s, 'API Admin Company', 7, 2, %s)
            RETURNING id
            """,
            (company_nmls_id, f"/branches/{company_nmls_id}"),
        ).fetchone()[0]
        regulator_id = connection.execute(
            """
            INSERT INTO regulators (name)
            VALUES (%s)
            RETURNING id
            """,
            (regulator_name,),
        ).fetchone()[0]
        connection.execute(
            """
            INSERT INTO individual_regulatory_actions (
                individual_id, action_source, summary
            )
            VALUES (%s, 'Test source', 'Admin regulatory action')
            """,
            (individual_id,),
        )
        connection.execute(
            """
            INSERT INTO individual_names (individual_id, name, name_type)
            VALUES (%s, 'Grace Hopper Alias', 'OTHER')
            """,
            (individual_id,),
        )
        connection.execute(
            """
            INSERT INTO individual_licenses (
                individual_id, regulator_name, license_type, license_status,
                license_number, original_issue_date, expiration_date
            )
            VALUES
                (%s, 'Test regulator', 'Mortgage', 'Expired',
                 'IND-EXPIRED', DATE '2030-01-01', DATE '2040-01-01'),
                (%s, 'Test regulator', 'Mortgage', 'Active',
                 'IND-ACTIVE', DATE '2020-01-01', DATE '2035-01-01'),
                (%s, 'Test regulator', 'Mortgage', 'Approved',
                 'IND-APPROVED', DATE '2020-01-01', DATE '2034-01-01')
            """,
            (individual_id, individual_id, individual_id),
        )
        connection.execute(
            """
            INSERT INTO employment_relationships (
                company_id, individual_id, authorization_status, is_active
            )
            VALUES (%s, %s, 'Authorized', TRUE)
            """,
            (company_id, individual_id),
        )
        connection.execute(
            """
            INSERT INTO company_names (company_id, name, name_type)
            VALUES (%s, 'Admin Company Trade Name', 'OTHER_TRADE')
            """,
            (company_id,),
        )
        company_license_id = connection.execute(
            """
            INSERT INTO company_licenses (
                company_id, nmls_license_record_id, regulator_id,
                license_name, license_number,
                authorized_to_conduct_business, is_active
            )
            VALUES (%s, %s, %s, 'Company Mortgage License',
                    'CO-ADMIN-LICENSE', TRUE, TRUE)
            RETURNING id
            """,
            (company_id, license_record_id, regulator_id),
        ).fetchone()[0]
        connection.execute(
            """
            INSERT INTO company_license_trade_names (
                company_license_id, trade_name
            )
            VALUES (%s, 'License Trade Name')
            """,
            (company_license_id,),
        )
        connection.execute(
            """
            INSERT INTO company_license_status_history (
                company_license_id, start_date, end_status_label,
                authorized_to_conduct_business
            )
            VALUES (%s, DATE '2020-01-01', 'Active', TRUE)
            """,
            (company_license_id,),
        )
        connection.execute(
            """
            INSERT INTO company_regulatory_actions (
                company_id, regulator_name, action_type
            )
            VALUES (%s, %s, 'Company action')
            """,
            (company_id, regulator_name),
        )

    try:
        with _client_for_role(database_pool, "admin") as client:
            individual_response = client.get(
                f"/api/individuals/{individual_id}"
            )
            company_response = client.get(f"/api/companies/{company_id}")
            openapi_response = client.get("/openapi.json")

        assert individual_response.status_code == 200
        individual_data = individual_response.json()
        assert individual_data["individual"]["display_name"] == "Grace B Hopper"
        assert individual_data["regulatory_actions"][0]["summary"] == (
            "Admin regulatory action"
        )
        assert individual_data["related"]["names"][0]["name"] == (
            "Grace Hopper Alias"
        )
        assert [
            license_["license_number"]
            for license_ in individual_data["related"]["licenses"]
        ] == ["IND-ACTIVE", "IND-APPROVED", "IND-EXPIRED"]
        individual_employment = individual_data["related"][
            "employment_relationships"
        ][0]
        assert individual_employment["company_nmls_id"] == company_nmls_id
        assert individual_employment["company_legal_name"] == "API Admin Company"

        assert company_response.status_code == 200
        company_data = company_response.json()
        assert company_data["company"]["display_name"] == "API Admin Company"
        assert company_data["company"]["active_branch_count"] == 7
        assert company_data["company"]["inactive_branch_count"] == 2
        assert company_data["company"]["branches_url"] == (
            f"/branches/{company_nmls_id}"
        )
        assert "branches" not in company_data
        assert company_data["related"]["names"][0]["name"] == (
            "Admin Company Trade Name"
        )
        assert company_data["related"]["licenses"][0]["license_number"] == (
            "CO-ADMIN-LICENSE"
        )
        assert company_data["related"]["license_trade_names"][0]["trade_name"] == (
            "License Trade Name"
        )
        assert company_data["related"]["license_status_history"][0][
            "end_status_label"
        ] == "Active"
        assert company_data["related"]["regulatory_actions"][0][
            "action_type"
        ] == "Company action"
        assert company_data["related"]["employment_relationships"][0][
            "individual_nmls_id"
        ] == individual_nmls_id

        assert openapi_response.status_code == 200
        openapi = openapi_response.json()
        documented_operations = (
            ("/api/entities", "EntityDirectoryResponse", ("401", "403")),
            (
                "/api/individuals/{entity_id}",
                "IndividualProfileResponse",
                ("401", "403", "404"),
            ),
            (
                "/api/companies/{entity_id}",
                "CompanyProfileResponse",
                ("401", "403", "404"),
            ),
        )
        for path, response_model, error_codes in documented_operations:
            operation = openapi["paths"][path]["get"]
            success_schema = operation["responses"]["200"]["content"][
                "application/json"
            ]["schema"]
            assert success_schema["$ref"].endswith(f"/{response_model}")
            for status_code in error_codes:
                error_schema = operation["responses"][status_code]["content"][
                    "application/json"
                ]["schema"]
                assert error_schema["$ref"].endswith("/APIErrorResponse")
        assert "related" in openapi["components"]["schemas"][
            "IndividualProfileResponse"
        ]["properties"]
    finally:
        with database_pool.connection() as connection:
            connection.execute(
                "DELETE FROM individuals WHERE id = %s",
                (individual_id,),
            )
            connection.execute(
                "DELETE FROM companies WHERE id = %s",
                (company_id,),
            )
            connection.execute(
                "DELETE FROM regulators WHERE id = %s",
                (regulator_id,),
            )
