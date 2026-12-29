from datetime import date, datetime
from typing import Any, Dict, List, Optional

from ninja import Schema
from pydantic import Field, model_serializer


class RegistrationIn(Schema):
    username: str = Field(..., max_length=150)
    password: str = Field(..., max_length=128)


class CredentialsIn(Schema):
    username: str = Field(..., max_length=150)
    password: str = Field(..., max_length=128)


class APIErrorOut(Schema):
    detail: str


class TokenErrorOut(APIErrorOut):
    code: str


class RegistrationOut(Schema):
    message: str


class LoginOut(Schema):
    id: int
    username: str
    role: str
    csrf_token: str


class CurrentUserOut(Schema):
    id: int
    username: str
    role: str


class RefreshOut(Schema):
    message: str


class OmitNullSchema(Schema):
    @model_serializer(mode="wrap")
    def _omit_none(self, handler):
        data = handler(self)
        return {key: value for key, value in data.items() if value is not None}


class IndividualDirectoryItemOut(OmitNullSchema):
    id: Optional[int] = None
    nmls_id: Optional[str] = None
    display_name: Optional[str] = None


class CompanyDirectoryItemOut(OmitNullSchema):
    id: Optional[int] = None
    nmls_id: Optional[str] = None
    legal_name: Optional[str] = None


class EntityDirectoryOut(Schema):
    individuals: List[IndividualDirectoryItemOut]
    companies: List[CompanyDirectoryItemOut]


class IndividualBasicProfileOut(OmitNullSchema):
    nmls_id: Optional[str] = None
    first_name: Optional[str] = None
    middle_name: Optional[str] = None
    last_name: Optional[str] = None
    display_name: Optional[str] = None
    other_names: Optional[str] = None
    prior_other_names: Optional[str] = None
    prior_legal_names: Optional[str] = None
    phone: Optional[str] = None
    fax: Optional[str] = None


class IndividualAdminProfileOut(IndividualBasicProfileOut):
    id: Optional[int] = None
    created_at: Optional[datetime] = None


class CompanyBasicProfileOut(OmitNullSchema):
    nmls_id: Optional[str] = None
    legal_name: Optional[str] = None
    display_name: Optional[str] = None
    street_address: Optional[str] = None
    mailing_address: Optional[str] = None
    phone: Optional[str] = None
    toll_free_number: Optional[str] = None
    fax: Optional[str] = None
    website: Optional[str] = None
    email: Optional[str] = None


class CompanyAdminProfileOut(CompanyBasicProfileOut):
    id: Optional[int] = None
    trade_name: Optional[str] = None
    created_at: Optional[datetime] = None
    sponsored_mlos: Optional[int] = None
    fiscal_year_end: Optional[str] = None
    formed_in: Optional[str] = None
    date_formed: Optional[date] = None
    stock_symbol: Optional[str] = None
    business_structure: Optional[str] = None
    has_regulatory_actions: Optional[bool] = None
    active_branch_count: Optional[int] = None
    inactive_branch_count: Optional[int] = None
    branches_url: Optional[str] = None


class IndividualRegulatoryActionOut(OmitNullSchema):
    id: Optional[int] = None
    action_source: Optional[str] = None
    authority_type: Optional[str] = None
    action_type: Optional[str] = None
    issue_date: Optional[date] = None
    summary: Optional[str] = None
    source_url: Optional[str] = None
    created_at: Optional[datetime] = None


class IndividualNameOut(OmitNullSchema):
    id: Optional[int] = None
    name: Optional[str] = None
    name_type: Optional[str] = None
    created_at: Optional[datetime] = None


class IndividualLicenseOut(OmitNullSchema):
    id: Optional[int] = None
    regulator_name: Optional[str] = None
    license_type: Optional[str] = None
    license_status: Optional[str] = None
    license_number: Optional[str] = None
    issue_date: Optional[date] = None
    original_issue_date: Optional[date] = None
    expiration_date: Optional[date] = None
    authorized_to_conduct_business: Optional[bool] = None
    status_date: Optional[date] = None
    renewed_through: Optional[str] = None
    regulator_url: Optional[str] = None
    complaint_url: Optional[str] = None
    created_at: Optional[datetime] = None


class IndividualLicenseStatusOut(OmitNullSchema):
    id: Optional[int] = None
    individual_license_id: Optional[int] = None
    agency: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    end_status_label: Optional[str] = None
    authorized_to_conduct_business: Optional[bool] = None
    temporary_authority_begin_date: Optional[date] = None
    regulator_name: Optional[str] = None
    license_type: Optional[str] = None
    license_number: Optional[str] = None


class IndividualOfficeLocationOut(OmitNullSchema):
    id: Optional[int] = None
    individual_id: Optional[int] = None
    company_name: Optional[str] = None
    company_nmls_id: Optional[str] = None
    street_address: Optional[str] = None
    city_state_zip: Optional[str] = None
    phone: Optional[str] = None
    created_at: Optional[datetime] = None


class EmploymentRelationshipOut(OmitNullSchema):
    id: Optional[int] = None
    company_id: Optional[int] = None
    individual_id: Optional[int] = None
    authorization_status: Optional[str] = None
    is_active: Optional[bool] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    created_at: Optional[datetime] = None
    company_nmls_id: Optional[str] = None
    company_legal_name: Optional[str] = None
    individual_nmls_id: Optional[str] = None
    individual_name: Optional[str] = None


class IndividualRelatedRecordsOut(OmitNullSchema):
    names: Optional[List[IndividualNameOut]] = None
    licenses: Optional[List[IndividualLicenseOut]] = None
    license_status_history: Optional[List[IndividualLicenseStatusOut]] = None
    office_locations: Optional[List[IndividualOfficeLocationOut]] = None
    employment_relationships: Optional[List[EmploymentRelationshipOut]] = None


class IndividualProfileAdminOut(Schema):
    individual: IndividualAdminProfileOut
    regulatory_actions: List[IndividualRegulatoryActionOut]
    related: IndividualRelatedRecordsOut


class IndividualProfileBasicOut(Schema):
    individual: IndividualBasicProfileOut
    regulatory_actions: List[IndividualRegulatoryActionOut]
    related: Dict[str, Any] = Field(default_factory=dict)


class CompanyNameOut(OmitNullSchema):
    id: Optional[int] = None
    name: Optional[str] = None
    name_type: Optional[str] = None
    created_at: Optional[datetime] = None


class CompanyLicenseOut(OmitNullSchema):
    id: Optional[int] = None
    company_id: Optional[int] = None
    nmls_license_record_id: Optional[int] = None
    regulator_id: Optional[int] = None
    resident_agent_id: Optional[int] = None
    license_name: Optional[str] = None
    license_number: Optional[str] = None
    authorized_to_conduct_business: Optional[bool] = None
    is_active: Optional[bool] = None
    original_issue_date: Optional[date] = None
    license_status: Optional[str] = None
    status_date: Optional[date] = None
    renewed_through: Optional[int] = None
    regulator_name: Optional[str] = None
    regulator_home_url: Optional[str] = None
    regulator_complaint_url: Optional[str] = None
    agent_company_name: Optional[str] = None
    agent_name: Optional[str] = None
    agent_title: Optional[str] = None
    agent_address: Optional[str] = None
    agent_phone: Optional[str] = None
    agent_fax: Optional[str] = None
    created_at: Optional[datetime] = None


class CompanyLicenseTradeNameOut(OmitNullSchema):
    id: Optional[int] = None
    company_license_id: Optional[int] = None
    trade_name: Optional[str] = None
    license_name: Optional[str] = None
    license_number: Optional[str] = None
    nmls_license_record_id: Optional[int] = None


class CompanyLicenseStatusOut(OmitNullSchema):
    id: Optional[int] = None
    company_license_id: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    end_status_label: Optional[str] = None
    authorized_to_conduct_business: Optional[bool] = None
    license_name: Optional[str] = None
    license_number: Optional[str] = None
    nmls_license_record_id: Optional[int] = None


class CompanyRegulatoryActionOut(OmitNullSchema):
    id: Optional[int] = None
    company_id: Optional[int] = None
    regulator_name: Optional[str] = None
    regulator_url: Optional[str] = None
    action_type: Optional[str] = None
    action_date: Optional[date] = None
    multi_state_action_id: Optional[str] = None
    docket_number: Optional[str] = None
    document_title: Optional[str] = None
    document_url: Optional[str] = None
    created_at: Optional[datetime] = None


class CompanyRelatedRecordsOut(OmitNullSchema):
    names: Optional[List[CompanyNameOut]] = None
    licenses: Optional[List[CompanyLicenseOut]] = None
    license_trade_names: Optional[List[CompanyLicenseTradeNameOut]] = None
    license_status_history: Optional[List[CompanyLicenseStatusOut]] = None
    regulatory_actions: Optional[List[CompanyRegulatoryActionOut]] = None
    employment_relationships: Optional[List[EmploymentRelationshipOut]] = None


class CompanyProfileAdminOut(Schema):
    company: CompanyAdminProfileOut
    related: CompanyRelatedRecordsOut


class CompanyProfileBasicOut(Schema):
    company: CompanyBasicProfileOut
    related: Dict[str, Any] = Field(default_factory=dict)
