from datetime import date
from pathlib import Path

from django.db import connection
from django.test import TestCase
from django.utils import timezone

from api.models import (
    Company,
    CompanyLicense,
    CompanyLicenseStatusHistory,
    CompanyLicenseTradeName,
    CompanyName,
    CompanyRegulatoryAction,
    EmploymentRelationship,
    Individual,
    IndividualLicense,
    IndividualLicenseStatusHistory,
    IndividualName,
    IndividualOfficeLocation,
    IndividualRegulatoryAction,
    Regulator,
    ResidentAgent,
)
from api.nmls_queries import (
    get_company_profile,
    get_individual_profile,
    list_companies,
    list_individuals,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


class NmlsQueriesOrmTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.cursor() as cursor:
            for filename in (
                "003_nmls_scraping_schema.sql",
                "004_company_nmls_details.sql",
                "005_expand_nmls_schema.sql",
            ):
                sql = (REPO_ROOT / "migrations" / filename).read_text(
                    encoding="utf-8"
                )
                cursor.execute(sql)

    def setUp(self):
        now = timezone.now()
        self.ind_named = Individual.objects.create(
            nmls_id="I-100",
            first_name="Ada",
            middle_name="M.",
            last_name="Lovelace",
            phone="555-0100",
            created_at=now,
        )
        self.ind_unnamed = Individual.objects.create(
            nmls_id="I-200",
            first_name="   ",
            last_name=None,
            created_at=now,
        )
        self.company = Company.objects.create(
            nmls_id="C-100",
            legal_name="Acme Lending LLC",
            trade_name="Acme",
            street_address="1 Main St",
            phone="555-0200",
            created_at=now,
        )
        self.regulator = Regulator.objects.create(
            name="State Dept",
            home_url="https://regulator.example",
            created_at=now,
        )
        self.agent = ResidentAgent.objects.create(
            company_name="Agent Corp",
            agent_name="Jane Doe",
            created_at=now,
        )
        IndividualName.objects.create(
            individual=self.ind_named,
            name="Ada Byron",
            name_type="PRIOR_LEGAL",
            created_at=now,
        )
        IndividualLicense.objects.create(
            individual=self.ind_named,
            regulator_name="State Dept",
            license_status="Inactive",
            license_number="IND-OLD",
            original_issue_date=date(2020, 1, 1),
            created_at=now,
        )
        ind_lic_active = IndividualLicense.objects.create(
            individual=self.ind_named,
            regulator_name="State Dept",
            license_type="Mortgage Loan Originator",
            license_status="Approved",
            license_number="IND-ACT",
            issue_date=date(2019, 2, 1),
            original_issue_date=date(2019, 1, 1),
            authorized_to_conduct_business=True,
            status_date=date(2024, 1, 15),
            renewed_through="2026",
            regulator_url="https://regulator.example/ind",
            complaint_url="https://regulator.example/complaint",
            created_at=now,
        )
        IndividualLicenseStatusHistory.objects.create(
            individual_license=ind_lic_active,
            agency="State Dept",
            start_date=None,
            end_status_label="Pending",
            authorized_to_conduct_business=False,
        )
        IndividualLicenseStatusHistory.objects.create(
            individual_license=ind_lic_active,
            agency="State Dept",
            start_date=date(2022, 1, 1),
            end_date=date(2023, 12, 31),
            end_status_label="Approved",
            authorized_to_conduct_business=True,
            temporary_authority_begin_date=date(2021, 12, 1),
        )
        IndividualOfficeLocation.objects.create(
            individual=self.ind_named,
            company_name="Beta Corp",
            company_nmls_id="C-200",
            street_address="2 Oak Ave",
            city_state_zip="Austin, TX 78701",
            phone=None,
            created_at=now,
        )
        IndividualOfficeLocation.objects.create(
            individual=self.ind_named,
            company_name="Acme Lending LLC",
            company_nmls_id="C-100",
            street_address="1 Main St",
            city_state_zip="Boston, MA 02101",
            phone="555-0201",
            created_at=now,
        )
        IndividualRegulatoryAction.objects.create(
            individual=self.ind_named,
            action_source="NMLS",
            summary="Order",
            created_at=now,
        )
        CompanyName.objects.create(
            company=self.company,
            name="Acme Alt",
            name_type="OTHER_TRADE",
            created_at=now,
        )
        cl = CompanyLicense.objects.create(
            company=self.company,
            nmls_license_record_id=9001,
            regulator=self.regulator,
            resident_agent=self.agent,
            license_name="Mortgage Lender",
            license_number="CO-1",
            authorized_to_conduct_business=True,
            is_active=True,
            created_at=now,
        )
        CompanyLicenseTradeName.objects.create(
            company_license=cl,
            trade_name="Acme Brand",
        )
        CompanyLicenseStatusHistory.objects.create(
            company_license=cl,
            start_date=date(2021, 1, 1),
            end_status_label="Active",
            authorized_to_conduct_business=True,
        )
        CompanyRegulatoryAction.objects.create(
            company=self.company,
            regulator_name="State Dept",
            action_type="Fine",
            created_at=now,
        )
        EmploymentRelationship.objects.create(
            company=self.company,
            individual=self.ind_named,
            authorization_status="Authorized",
            is_active=True,
            created_at=now,
        )

    def test_list_individuals_and_companies(self):
        inds = list_individuals()
        self.assertEqual(len(inds), 2)
        self.assertEqual(inds[0]["display_name"], "Ada M. Lovelace")
        self.assertEqual(inds[1]["display_name"], "Unnamed individual")

        comps = list_companies()
        self.assertEqual(
            comps,
            [
                {
                    "id": self.company.id,
                    "nmls_id": "C-100",
                    "legal_name": "Acme Lending LLC",
                }
            ],
        )

    def test_get_individual_profile_narrow_and_admin(self):
        self.assertIsNone(get_individual_profile(999999, is_admin=False))

        basic = get_individual_profile(self.ind_named.id, is_admin=False)
        self.assertNotIn("id", basic["individual"])
        self.assertEqual(basic["individual"]["display_name"], "Ada M. Lovelace")
        self.assertEqual(len(basic["regulatory_actions"]), 1)
        self.assertEqual(basic["related"], {})

        admin = get_individual_profile(self.ind_named.id, is_admin=True)
        self.assertEqual(admin["individual"]["id"], self.ind_named.id)
        self.assertEqual(admin["related"]["names"][0]["name"], "Ada Byron")
        self.assertEqual(
            [lic["license_number"] for lic in admin["related"]["licenses"]],
            ["IND-ACT", "IND-OLD"],
        )
        active_lic = admin["related"]["licenses"][0]
        self.assertEqual(active_lic["issue_date"], date(2019, 2, 1))
        self.assertTrue(active_lic["authorized_to_conduct_business"])
        self.assertEqual(active_lic["status_date"], date(2024, 1, 15))
        self.assertEqual(active_lic["renewed_through"], "2026")
        self.assertEqual(
            active_lic["regulator_url"], "https://regulator.example/ind"
        )
        self.assertEqual(
            active_lic["complaint_url"], "https://regulator.example/complaint"
        )
        history = admin["related"]["license_status_history"]
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["start_date"], date(2022, 1, 1))
        self.assertEqual(history[0]["end_date"], date(2023, 12, 31))
        self.assertEqual(history[0]["end_status_label"], "Approved")
        self.assertTrue(history[0]["authorized_to_conduct_business"])
        self.assertEqual(
            history[0]["temporary_authority_begin_date"], date(2021, 12, 1)
        )
        self.assertEqual(history[0]["regulator_name"], "State Dept")
        self.assertEqual(
            history[0]["license_type"], "Mortgage Loan Originator"
        )
        self.assertEqual(history[0]["license_number"], "IND-ACT")
        self.assertIsNone(history[1]["start_date"])
        offices = admin["related"]["office_locations"]
        self.assertEqual(
            [office["company_name"] for office in offices],
            ["Acme Lending LLC", "Beta Corp"],
        )
        self.assertEqual(offices[0]["company_nmls_id"], "C-100")
        self.assertEqual(offices[0]["street_address"], "1 Main St")
        self.assertEqual(offices[0]["city_state_zip"], "Boston, MA 02101")
        self.assertEqual(offices[0]["phone"], "555-0201")
        self.assertIsNone(offices[1]["phone"])
        self.assertEqual(
            admin["related"]["employment_relationships"][0]["company_nmls_id"],
            "C-100",
        )

    def test_get_company_profile_narrow_and_admin(self):
        self.assertIsNone(get_company_profile(999999, is_admin=False))

        basic = get_company_profile(self.company.id, is_admin=False)
        self.assertNotIn("id", basic["company"])
        self.assertNotIn("trade_name", basic["company"])
        self.assertEqual(basic["company"]["display_name"], "Acme Lending LLC")
        self.assertEqual(basic["related"], {})

        admin = get_company_profile(self.company.id, is_admin=True)
        self.assertEqual(admin["company"]["trade_name"], "Acme")
        self.assertEqual(
            admin["related"]["licenses"][0]["regulator_name"], "State Dept"
        )
        self.assertEqual(
            admin["related"]["licenses"][0]["agent_name"], "Jane Doe"
        )
        self.assertEqual(
            admin["related"]["license_trade_names"][0]["trade_name"],
            "Acme Brand",
        )
        self.assertEqual(
            admin["related"]["license_status_history"][0]["end_status_label"],
            "Active",
        )
        self.assertEqual(
            admin["related"]["regulatory_actions"][0]["action_type"], "Fine"
        )
        self.assertEqual(
            admin["related"]["employment_relationships"][0][
                "individual_name"
            ],
            "Ada M. Lovelace",
        )
