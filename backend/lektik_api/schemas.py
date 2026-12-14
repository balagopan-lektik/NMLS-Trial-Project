from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field


class APIErrorResponse(BaseModel):
    detail: str


class EntityListIndividual(BaseModel):
    id: int
    nmls_id: str
    display_name: str


class EntityListCompany(BaseModel):
    id: int
    nmls_id: str
    legal_name: str


class EntityDirectoryResponse(BaseModel):
    individuals: list[EntityListIndividual]
    companies: list[EntityListCompany]


class OpenAPIModel(BaseModel):
    model_config = ConfigDict(extra="allow")


class IndividualRecord(OpenAPIModel):
    id: int | None = None
    nmls_id: str
    first_name: str | None = None
    middle_name: str | None = None
    last_name: str | None = None
    display_name: str | None = None
    other_names: str | None = None
    prior_other_names: str | None = None
    prior_legal_names: str | None = None
    phone: str | None = None
    fax: str | None = None
    created_at: datetime | None = None


class IndividualRegulatoryAction(OpenAPIModel):
    id: int | None = None
    action_source: str
    authority_type: str | None = None
    action_type: str | None = None
    issue_date: date | None = None
    summary: str | None = None
    source_url: str | None = None


class IndividualName(OpenAPIModel):
    id: int | None = None
    name: str
    name_type: str
    created_at: datetime | None = None


class IndividualLicense(OpenAPIModel):
    id: int | None = None
    regulator_name: str
    license_type: str | None = None
    license_status: str | None = None
    license_number: str | None = None
    issue_date: date | None = None
    original_issue_date: date | None = None
    expiration_date: date | None = None
    created_at: datetime | None = None


class EmploymentRelationship(OpenAPIModel):
    id: int | None = None
    company_id: int | None = None
    individual_id: int | None = None
    authorization_status: str | None = None
    is_active: bool | None = None
    start_date: date | None = None
    end_date: date | None = None
    created_at: datetime | None = None
    company_nmls_id: str | None = None
    company_legal_name: str | None = None
    individual_nmls_id: str | None = None
    individual_name: str | None = None


class IndividualRelatedRecords(BaseModel):
    names: list[IndividualName] = Field(default_factory=list)
    licenses: list[IndividualLicense] = Field(default_factory=list)
    employment_relationships: list[EmploymentRelationship] = Field(
        default_factory=list
    )


class IndividualProfileResponse(BaseModel):
    individual: IndividualRecord
    regulatory_actions: list[IndividualRegulatoryAction]
    related: IndividualRelatedRecords


class CompanyRecord(OpenAPIModel):
    id: int | None = None
    nmls_id: str
    legal_name: str
    display_name: str | None = None
    trade_name: str | None = None
    phone: str | None = None
    fax: str | None = None
    website: str | None = None
    created_at: datetime | None = None
    street_address: str | None = None
    mailing_address: str | None = None
    toll_free_number: str | None = None
    email: str | None = None
    sponsored_mlos: int | None = None
    fiscal_year_end: str | None = None
    formed_in: str | None = None
    date_formed: date | None = None
    stock_symbol: str | None = None
    business_structure: str | None = None
    has_regulatory_actions: bool | None = None
    active_branch_count: int | None = None
    inactive_branch_count: int | None = None
    branches_url: str | None = None


class CompanyName(OpenAPIModel):
    id: int | None = None
    name: str
    name_type: str
    created_at: datetime | None = None


class CompanyLicense(OpenAPIModel):
    id: int | None = None
    company_id: int | None = None
    nmls_license_record_id: int
    regulator_id: int | None = None
    resident_agent_id: int | None = None
    license_name: str
    license_number: str | None = None
    authorized_to_conduct_business: bool
    is_active: bool
    original_issue_date: date | None = None
    license_status: str | None = None
    status_date: date | None = None
    renewed_through: int | None = None
    regulator_name: str | None = None
    regulator_home_url: str | None = None
    regulator_complaint_url: str | None = None
    agent_company_name: str | None = None
    agent_name: str | None = None
    agent_title: str | None = None
    agent_address: str | None = None
    agent_phone: str | None = None
    agent_fax: str | None = None
    created_at: datetime | None = None


class CompanyLicenseTradeName(OpenAPIModel):
    id: int | None = None
    company_license_id: int
    trade_name: str
    license_name: str
    license_number: str | None = None
    nmls_license_record_id: int


class CompanyLicenseStatus(OpenAPIModel):
    id: int | None = None
    company_license_id: int
    start_date: date
    end_date: date | None = None
    end_status_label: str | None = None
    authorized_to_conduct_business: bool
    license_name: str
    license_number: str | None = None
    nmls_license_record_id: int


class CompanyRegulatoryAction(OpenAPIModel):
    id: int | None = None
    company_id: int | None = None
    regulator_name: str
    regulator_url: str | None = None
    action_type: str
    action_date: date | None = None
    multi_state_action_id: str | None = None
    docket_number: str | None = None
    document_title: str | None = None
    document_url: str | None = None
    created_at: datetime | None = None


class CompanyRelatedRecords(BaseModel):
    names: list[CompanyName] = Field(default_factory=list)
    licenses: list[CompanyLicense] = Field(default_factory=list)
    license_trade_names: list[CompanyLicenseTradeName] = Field(default_factory=list)
    license_status_history: list[CompanyLicenseStatus] = Field(default_factory=list)
    regulatory_actions: list[CompanyRegulatoryAction] = Field(default_factory=list)
    employment_relationships: list[EmploymentRelationship] = Field(
        default_factory=list
    )


class CompanyProfileResponse(BaseModel):
    company: CompanyRecord
    related: CompanyRelatedRecords
