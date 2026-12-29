from django.db.models import Case, F, Func, IntegerField, TextField, Value, When
from django.db.models.functions import Coalesce, Greatest, NullIf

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
)


def _trimmed_nonempty(field_name):
    return NullIf(Func(F(field_name), function="btrim"), Value(""))


def _concat_ws_name(prefix=""):
    return Func(
        Value(" "),
        _trimmed_nonempty(f"{prefix}first_name"),
        _trimmed_nonempty(f"{prefix}middle_name"),
        _trimmed_nonempty(f"{prefix}last_name"),
        function="concat_ws",
        output_field=TextField(),
    )


def _full_name_expr(prefix=""):
    return NullIf(
        _concat_ws_name(prefix),
        Value("", output_field=TextField()),
        output_field=TextField(),
    )


def list_individuals():
    return list(
        Individual.objects.annotate(
            display_name=Coalesce(
                _full_name_expr(),
                Value("Unnamed individual"),
                output_field=TextField(),
            )
        )
        .order_by(
            F("last_name").asc(nulls_last=True),
            F("first_name").asc(nulls_last=True),
            "id",
        )
        .values("id", "nmls_id", "display_name")
    )


def list_companies():
    return list(
        Company.objects.order_by("legal_name", "id").values(
            "id", "nmls_id", "legal_name"
        )
    )


def get_individual_profile(entity_id, is_admin):
    fields = (
        (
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
            "created_at",
            "display_name",
        )
        if is_admin
        else (
            "nmls_id",
            "first_name",
            "middle_name",
            "last_name",
            "phone",
            "fax",
            "other_names",
            "prior_other_names",
            "prior_legal_names",
            "display_name",
        )
    )
    individual = (
        Individual.objects.filter(id=entity_id)
        .annotate(display_name=_full_name_expr())
        .values(*fields)
        .first()
    )
    if individual is None:
        return None

    regulatory_actions = list(
        IndividualRegulatoryAction.objects.filter(individual_id=entity_id)
        .order_by(F("issue_date").asc(nulls_last=True), "id")
        .values(
            "id",
            "action_source",
            "authority_type",
            "action_type",
            "issue_date",
            "summary",
            "source_url",
            "created_at",
        )
    )
    related = {}
    if is_admin:
        related = {
            "names": list(
                IndividualName.objects.filter(individual_id=entity_id)
                .order_by("name_type", "name", "id")
                .values("id", "name", "name_type", "created_at")
            ),
            "licenses": list(
                IndividualLicense.objects.filter(individual_id=entity_id)
                .annotate(
                    _status_priority=Case(
                        When(
                            license_status__iregex=r"^(approved|active)$",
                            then=Value(0),
                        ),
                        default=Value(1),
                        output_field=IntegerField(),
                    ),
                    _latest_date=Greatest(
                        "original_issue_date", "expiration_date"
                    ),
                )
                .order_by(
                    "_status_priority",
                    F("_latest_date").desc(nulls_last=True),
                    "id",
                )
                .values(
                    "id",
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
                    "created_at",
                )
            ),
            "license_status_history": list(
                IndividualLicenseStatusHistory.objects.filter(
                    individual_license__individual_id=entity_id
                )
                .annotate(
                    regulator_name=F("individual_license__regulator_name"),
                    license_type=F("individual_license__license_type"),
                    license_number=F("individual_license__license_number"),
                )
                .order_by(
                    "individual_license_id",
                    F("start_date").asc(nulls_last=True),
                    "id",
                )
                .values(
                    "id",
                    "individual_license_id",
                    "agency",
                    "start_date",
                    "end_date",
                    "end_status_label",
                    "authorized_to_conduct_business",
                    "temporary_authority_begin_date",
                    "regulator_name",
                    "license_type",
                    "license_number",
                )
            ),
            "office_locations": list(
                IndividualOfficeLocation.objects.filter(individual_id=entity_id)
                .order_by("company_name", "id")
                .values(
                    "id",
                    "individual_id",
                    "company_name",
                    "company_nmls_id",
                    "street_address",
                    "city_state_zip",
                    "phone",
                    "created_at",
                )
            ),
            "employment_relationships": list(
                EmploymentRelationship.objects.filter(individual_id=entity_id)
                .annotate(
                    company_nmls_id=F("company__nmls_id"),
                    company_legal_name=F("company__legal_name"),
                )
                .order_by(F("start_date").asc(nulls_last=True), "id")
                .values(
                    "id",
                    "company_id",
                    "individual_id",
                    "authorization_status",
                    "is_active",
                    "start_date",
                    "end_date",
                    "created_at",
                    "company_nmls_id",
                    "company_legal_name",
                )
            ),
        }

    return {
        "individual": individual,
        "regulatory_actions": regulatory_actions,
        "related": related,
    }


def get_company_profile(entity_id, is_admin):
    fields = (
        (
            "id",
            "nmls_id",
            "legal_name",
            "trade_name",
            "phone",
            "fax",
            "website",
            "created_at",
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
            "display_name",
        )
        if is_admin
        else (
            "nmls_id",
            "legal_name",
            "street_address",
            "mailing_address",
            "phone",
            "toll_free_number",
            "fax",
            "website",
            "email",
            "display_name",
        )
    )
    company = (
        Company.objects.filter(id=entity_id)
        .annotate(display_name=F("legal_name"))
        .values(*fields)
        .first()
    )
    if company is None:
        return None

    related = {}
    if is_admin:
        related = {
            "names": list(
                CompanyName.objects.filter(company_id=entity_id)
                .order_by("name_type", "name", "id")
                .values("id", "name", "name_type", "created_at")
            ),
            "licenses": list(
                CompanyLicense.objects.filter(company_id=entity_id)
                .annotate(
                    regulator_name=F("regulator__name"),
                    regulator_home_url=F("regulator__home_url"),
                    regulator_complaint_url=F("regulator__complaint_url"),
                    agent_company_name=F("resident_agent__company_name"),
                    agent_name=F("resident_agent__agent_name"),
                    agent_title=F("resident_agent__title"),
                    agent_address=F("resident_agent__address"),
                    agent_phone=F("resident_agent__phone"),
                    agent_fax=F("resident_agent__fax"),
                    _latest_date=Greatest("status_date", "original_issue_date"),
                )
                .order_by(
                    "-is_active",
                    F("_latest_date").desc(nulls_last=True),
                    "id",
                )
                .values(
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
                    "created_at",
                    "regulator_name",
                    "regulator_home_url",
                    "regulator_complaint_url",
                    "agent_company_name",
                    "agent_name",
                    "agent_title",
                    "agent_address",
                    "agent_phone",
                    "agent_fax",
                )
            ),
            "license_trade_names": list(
                CompanyLicenseTradeName.objects.filter(
                    company_license__company_id=entity_id
                )
                .annotate(
                    license_name=F("company_license__license_name"),
                    license_number=F("company_license__license_number"),
                    nmls_license_record_id=F(
                        "company_license__nmls_license_record_id"
                    ),
                )
                .order_by("company_license_id", "trade_name")
                .values(
                    "id",
                    "company_license_id",
                    "trade_name",
                    "license_name",
                    "license_number",
                    "nmls_license_record_id",
                )
            ),
            "license_status_history": list(
                CompanyLicenseStatusHistory.objects.filter(
                    company_license__company_id=entity_id
                )
                .annotate(
                    license_name=F("company_license__license_name"),
                    license_number=F("company_license__license_number"),
                    nmls_license_record_id=F(
                        "company_license__nmls_license_record_id"
                    ),
                )
                .order_by("company_license_id", "start_date")
                .values(
                    "id",
                    "company_license_id",
                    "start_date",
                    "end_date",
                    "end_status_label",
                    "authorized_to_conduct_business",
                    "license_name",
                    "license_number",
                    "nmls_license_record_id",
                )
            ),
            "regulatory_actions": list(
                CompanyRegulatoryAction.objects.filter(company_id=entity_id)
                .order_by(F("action_date").asc(nulls_last=True), "id")
                .values(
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
                    "created_at",
                )
            ),
            "employment_relationships": list(
                EmploymentRelationship.objects.filter(company_id=entity_id)
                .annotate(
                    individual_nmls_id=F("individual__nmls_id"),
                    individual_name=_concat_ws_name("individual__"),
                )
                .order_by(F("start_date").asc(nulls_last=True), "id")
                .values(
                    "id",
                    "company_id",
                    "individual_id",
                    "authorization_status",
                    "is_active",
                    "start_date",
                    "end_date",
                    "created_at",
                    "individual_nmls_id",
                    "individual_name",
                )
            ),
        }

    return {"company": company, "related": related}
