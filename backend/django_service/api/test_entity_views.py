import json
from datetime import date, datetime, timezone
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Role


User = get_user_model()


def client_for_role(role):
    user = User.objects.create_user(
        username=f"entity-{role}",
        password="entity-test-password",
        role=role,
    )
    client = Client()
    client.cookies[settings.JWT_ACCESS_COOKIE_NAME] = str(
        RefreshToken.for_user(user).access_token
    )
    return client


class EntityDirectoryViewTests(TestCase):
    @patch("api.entity_router.list_companies")
    @patch("api.entity_router.list_individuals")
    def test_directory_lists_only_categories_permitted_for_each_role(
        self,
        list_individuals,
        list_companies,
    ):
        individuals = [
            {"id": 1, "nmls_id": "I-1", "display_name": "Ada Lovelace"}
        ]
        companies = [
            {"id": 2, "nmls_id": "C-1", "legal_name": "Example LLC"}
        ]
        list_individuals.return_value = individuals
        list_companies.return_value = companies

        expectations = {
            Role.ADMIN: (individuals, companies, True, True),
            Role.GENERAL: (individuals, companies, True, True),
            Role.INDIVIDUAL: (individuals, [], True, False),
            Role.COMPANY: ([], companies, False, True),
        }
        for role, (expected_individuals, expected_companies, call_i, call_c) in (
            expectations.items()
        ):
            list_individuals.reset_mock()
            list_companies.reset_mock()

            response = client_for_role(role).get("/api/entities")

            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                response.json(),
                {
                    "individuals": expected_individuals,
                    "companies": expected_companies,
                },
            )
            self.assertEqual(list_individuals.called, call_i)
            self.assertEqual(list_companies.called, call_c)

    def test_directory_requires_authentication(self):
        response = Client().get("/api/entities")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"detail": "Authentication required"})

    @patch("api.entity_router.list_companies")
    @patch("api.entity_router.list_individuals")
    def test_directory_denies_unknown_role_before_querying(
        self,
        list_individuals,
        list_companies,
    ):
        response = client_for_role("unknown").get("/api/entities")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"detail": "Forbidden"})
        list_individuals.assert_not_called()
        list_companies.assert_not_called()


class EntityProfileViewTests(TestCase):
    def setUp(self):
        self.individual = {
            "id": 7,
            "nmls_id": "I-7",
            "first_name": "Ada",
            "middle_name": None,
            "last_name": "Lovelace",
            "display_name": "Ada Lovelace",
            "phone": "555-0101",
            "fax": None,
            "other_names": None,
            "prior_other_names": None,
            "prior_legal_names": None,
            "created_at": datetime(2024, 1, 1, tzinfo=timezone.utc),
            "unprojected_secret": "must not be returned",
        }
        self.company = {
            "id": 9,
            "nmls_id": "C-9",
            "legal_name": "Example LLC",
            "display_name": "Example LLC",
            "street_address": "1 Main Street",
            "mailing_address": None,
            "phone": "555-0201",
            "toll_free_number": None,
            "fax": None,
            "website": None,
            "email": None,
            "trade_name": "private trade name",
            "sponsored_mlos": 42,
            "active_branch_count": 3,
            "inactive_branch_count": 1,
            "branches_url": "/branches/C-9",
            "created_at": datetime(2024, 1, 1, tzinfo=timezone.utc),
            "date_formed": date(2000, 1, 1),
            "unprojected_secret": "must not be returned",
        }

    @patch("api.entity_router.get_individual_profile")
    def test_individual_profile_allowlist_and_role_access(self, get_profile):
        get_profile.return_value = {
            "individual": self.individual,
            "regulatory_actions": [],
            "related": {
                "names": [{"id": 1, "name": "Alias", "name_type": "OTHER"}],
                "licenses": [
                    {
                        "id": 4,
                        "license_number": "IND-4",
                        "regulator_url": "https://regulator.example/ind",
                    }
                ],
                "license_status_history": [
                    {
                        "id": 6,
                        "individual_license_id": 4,
                        "agency": "State regulator",
                        "end_status_label": "Approved",
                    }
                ],
                "office_locations": [
                    {
                        "id": 8,
                        "company_name": "Example LLC",
                        "company_nmls_id": "C-9",
                    }
                ],
                "employment_relationships": [],
            },
        }
        allowed_fields = {
            "nmls_id",
            "first_name",
            "last_name",
            "display_name",
            "phone",
        }
        for role in (Role.GENERAL, Role.INDIVIDUAL):
            response = client_for_role(role).get("/api/individuals/7")

            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                set(response.json()["individual"]),
                allowed_fields,
            )
            self.assertEqual(response.json()["related"], {})
            self.assertFalse(response.json()["regulatory_actions"])
            get_profile.assert_called_with(7, is_admin=False)
            get_profile.reset_mock()

        denied = client_for_role(Role.COMPANY).get("/api/individuals/7")
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json(), {"detail": "Forbidden"})
        get_profile.assert_not_called()

    @patch("api.entity_router.get_individual_profile")
    def test_admin_individual_profile_includes_projected_details(self, get_profile):
        get_profile.return_value = {
            "individual": self.individual,
            "regulatory_actions": [
                {
                    "id": 3,
                    "action_source": "NMLS",
                    "issue_date": date(2024, 1, 1),
                    "summary": "Action summary",
                    "unprojected_secret": "must not be returned",
                }
            ],
            "related": {
                "names": [
                    {"id": 1, "name": "Alias", "name_type": "OTHER"}
                ],
                "licenses": [
                    {
                        "id": 4,
                        "regulator_name": "State regulator",
                        "license_type": "Mortgage",
                        "license_status": "Active",
                        "license_number": "IND-4",
                        "issue_date": date(2024, 1, 1),
                        "authorized_to_conduct_business": True,
                        "status_date": date(2024, 2, 1),
                        "renewed_through": "2026",
                        "regulator_url": "https://regulator.example/ind",
                        "complaint_url": None,
                    }
                ],
                "license_status_history": [
                    {
                        "id": 6,
                        "individual_license_id": 4,
                        "agency": "State regulator",
                        "start_date": date(2023, 1, 1),
                        "end_date": None,
                        "end_status_label": "Approved",
                        "authorized_to_conduct_business": True,
                        "temporary_authority_begin_date": date(2022, 12, 1),
                        "regulator_name": "State regulator",
                        "license_type": "Mortgage",
                        "license_number": "IND-4",
                    }
                ],
                "office_locations": [
                    {
                        "id": 8,
                        "company_name": "Example LLC",
                        "company_nmls_id": "C-9",
                        "street_address": "1 Main Street",
                        "city_state_zip": "Boston, MA 02101",
                        "phone": None,
                    }
                ],
                "employment_relationships": [
                    {
                        "id": 5,
                        "company_id": 9,
                        "individual_id": 7,
                        "authorization_status": "Authorized",
                        "is_active": True,
                        "company_nmls_id": "C-9",
                        "company_legal_name": "Example LLC",
                    }
                ],
            },
        }

        response = client_for_role(Role.ADMIN).get("/api/individuals/7")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertNotIn("page_title", payload["individual"])
        self.assertNotIn("unprojected_secret", payload["individual"])
        self.assertNotIn("fax", payload["individual"])
        self.assertEqual(payload["related"]["names"][0]["name"], "Alias")
        self.assertEqual(
            payload["related"]["licenses"][0]["license_number"],
            "IND-4",
        )
        license_payload = payload["related"]["licenses"][0]
        self.assertEqual(license_payload["issue_date"], "2024-01-01")
        self.assertTrue(license_payload["authorized_to_conduct_business"])
        self.assertEqual(license_payload["status_date"], "2024-02-01")
        self.assertEqual(license_payload["renewed_through"], "2026")
        self.assertEqual(
            license_payload["regulator_url"], "https://regulator.example/ind"
        )
        self.assertNotIn("complaint_url", license_payload)
        history_payload = payload["related"]["license_status_history"][0]
        self.assertEqual(history_payload["start_date"], "2023-01-01")
        self.assertNotIn("end_date", history_payload)
        self.assertEqual(history_payload["end_status_label"], "Approved")
        self.assertTrue(history_payload["authorized_to_conduct_business"])
        self.assertEqual(
            history_payload["temporary_authority_begin_date"], "2022-12-01"
        )
        self.assertEqual(history_payload["regulator_name"], "State regulator")
        self.assertEqual(history_payload["license_type"], "Mortgage")
        self.assertEqual(history_payload["license_number"], "IND-4")
        office_payload = payload["related"]["office_locations"][0]
        self.assertEqual(office_payload["company_name"], "Example LLC")
        self.assertEqual(office_payload["company_nmls_id"], "C-9")
        self.assertEqual(office_payload["street_address"], "1 Main Street")
        self.assertEqual(office_payload["city_state_zip"], "Boston, MA 02101")
        self.assertNotIn("phone", office_payload)
        self.assertEqual(
            payload["related"]["employment_relationships"][0][
                "company_nmls_id"
            ],
            "C-9",
        )
        self.assertEqual(payload["regulatory_actions"][0]["summary"], "Action summary")
        get_profile.assert_called_once_with(7, is_admin=True)

    @patch("api.entity_router.get_company_profile")
    def test_company_profile_allowlist_and_role_access(self, get_profile):
        get_profile.return_value = {
            "company": self.company,
            "related": {
                "names": [{"id": 2, "name": "Alt", "name_type": "OTHER_TRADE"}],
                "licenses": [],
            },
        }
        allowed_fields = {
            "nmls_id",
            "legal_name",
            "display_name",
            "street_address",
            "phone",
        }
        for role in (Role.GENERAL, Role.COMPANY):
            response = client_for_role(role).get("/api/companies/9")

            self.assertEqual(response.status_code, 200)
            self.assertEqual(set(response.json()["company"]), allowed_fields)
            self.assertEqual(response.json()["related"], {})
            get_profile.assert_called_with(9, is_admin=False)
            get_profile.reset_mock()

        denied = client_for_role(Role.INDIVIDUAL).get("/api/companies/9")
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json(), {"detail": "Forbidden"})
        get_profile.assert_not_called()

    @patch("api.entity_router.get_company_profile")
    def test_admin_company_profile_includes_full_projection(self, get_profile):
        get_profile.return_value = {
            "company": self.company,
            "related": {
                "names": [{"id": 2, "name": "Alt", "name_type": "OTHER_TRADE"}],
                "licenses": [
                    {
                        "id": 3,
                        "company_id": 9,
                        "nmls_license_record_id": 9001,
                        "license_name": "Company Mortgage",
                        "license_number": "CO-3",
                        "authorized_to_conduct_business": True,
                        "is_active": True,
                        "regulator_name": "State regulator",
                    }
                ],
                "license_trade_names": [
                    {
                        "id": 4,
                        "company_license_id": 3,
                        "trade_name": "Other Brand",
                        "license_name": "Company Mortgage",
                        "nmls_license_record_id": 9001,
                    }
                ],
                "license_status_history": [
                    {
                        "id": 5,
                        "company_license_id": 3,
                        "start_date": date(2020, 1, 1),
                        "end_status_label": "Active",
                        "authorized_to_conduct_business": True,
                        "license_name": "Company Mortgage",
                        "nmls_license_record_id": 9001,
                    }
                ],
                "regulatory_actions": [
                    {
                        "id": 6,
                        "company_id": 9,
                        "regulator_name": "State regulator",
                        "action_type": "Consent order",
                    }
                ],
                "employment_relationships": [
                    {
                        "id": 7,
                        "company_id": 9,
                        "individual_id": 7,
                        "individual_nmls_id": "I-7",
                        "individual_name": "Ada Lovelace",
                    }
                ],
            },
        }

        response = client_for_role(Role.ADMIN).get("/api/companies/9")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertNotIn("page_title", payload["company"])
        self.assertEqual(payload["company"]["trade_name"], "private trade name")
        self.assertEqual(payload["company"]["active_branch_count"], 3)
        self.assertEqual(payload["company"]["inactive_branch_count"], 1)
        self.assertEqual(payload["company"]["branches_url"], "/branches/C-9")
        self.assertNotIn("branches", payload)
        self.assertEqual(payload["company"]["date_formed"], "2000-01-01")
        self.assertNotIn("unprojected_secret", payload["company"])
        self.assertEqual(payload["related"]["names"][0]["name"], "Alt")
        self.assertEqual(payload["related"]["licenses"][0]["license_number"], "CO-3")
        self.assertEqual(
            payload["related"]["license_trade_names"][0]["trade_name"],
            "Other Brand",
        )
        self.assertEqual(
            payload["related"]["license_status_history"][0]["end_status_label"],
            "Active",
        )
        self.assertEqual(
            payload["related"]["regulatory_actions"][0]["action_type"],
            "Consent order",
        )
        self.assertEqual(
            payload["related"]["employment_relationships"][0][
                "individual_nmls_id"
            ],
            "I-7",
        )
        get_profile.assert_called_once_with(9, is_admin=True)

    @patch("api.entity_router.get_individual_profile")
    @patch("api.entity_router.get_company_profile")
    def test_invalid_and_missing_profiles_use_not_found_contract(
        self,
        get_company_profile,
        get_individual_profile,
    ):
        get_individual_profile.return_value = None
        get_company_profile.return_value = None
        client = client_for_role(Role.ADMIN)

        missing = client.get("/api/individuals/999")
        invalid = client.get("/api/companies/not-an-id")

        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json(), {"detail": "Not found"})
        self.assertEqual(invalid.status_code, 404)
        self.assertEqual(invalid.json(), {"detail": "Not found"})
        get_company_profile.assert_not_called()

    def test_openapi_documents_entity_routes_and_error_contracts(self):
        response = Client().get(
            "/api/schema",
            HTTP_ACCEPT="application/json",
        )

        self.assertEqual(response.status_code, 200)
        schema = json.loads(response.content)
        self.assertIn("/api/auth/register", schema["paths"])
        self.assertIn("/api/auth/login", schema["paths"])
        self.assertIn("/api/auth/me", schema["paths"])
        self.assertIn("/api/auth/refresh", schema["paths"])
        self.assertIn("/api/auth/logout", schema["paths"])
        self.assertEqual(
            schema["components"]["securitySchemes"]["CookieJWTAuth"],
            {
                "type": "apiKey",
                "in": "cookie",
                "name": settings.JWT_ACCESS_COOKIE_NAME,
            },
        )
        operations = (
            ("/api/entities", ("401", "403")),
            ("/api/individuals/{entity_id}", ("401", "403", "404")),
            ("/api/companies/{entity_id}", ("401", "403", "404")),
        )
        for path, error_codes in operations:
            operation = schema["paths"][path]["get"]
            self.assertIn("200", operation["responses"])
            for error_code in error_codes:
                self.assertIn(error_code, operation["responses"])
                response_schema = operation["responses"][error_code][
                    "content"
                ]["application/json"]["schema"]
                error_name = response_schema["$ref"].rsplit("/", 1)[-1]
                self.assertIn(
                    "detail",
                    schema["components"]["schemas"][error_name]["properties"],
                )
