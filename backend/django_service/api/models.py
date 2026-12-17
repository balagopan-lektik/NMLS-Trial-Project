from django.db import models


class Regulator(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=255, unique=True)
    home_url = models.TextField(null=True, blank=True)
    complaint_url = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "regulators"


class ResidentAgent(models.Model):
    id = models.BigAutoField(primary_key=True)
    company_name = models.CharField(max_length=255, null=True, blank=True)
    agent_name = models.CharField(max_length=255, null=True, blank=True)
    title = models.CharField(max_length=255, null=True, blank=True)
    address = models.TextField(null=True, blank=True)
    phone = models.CharField(max_length=50, null=True, blank=True)
    fax = models.CharField(max_length=50, null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "resident_agents"


class Individual(models.Model):
    id = models.BigAutoField(primary_key=True)
    nmls_id = models.CharField(max_length=50, unique=True)
    first_name = models.CharField(max_length=100, null=True, blank=True)
    middle_name = models.CharField(max_length=100, null=True, blank=True)
    last_name = models.CharField(max_length=100, null=True, blank=True)
    other_names = models.TextField(null=True, blank=True)
    prior_other_names = models.TextField(null=True, blank=True)
    prior_legal_names = models.TextField(null=True, blank=True)
    phone = models.CharField(max_length=50, null=True, blank=True)
    fax = models.CharField(max_length=50, null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "individuals"


class IndividualName(models.Model):
    id = models.BigAutoField(primary_key=True)
    individual = models.ForeignKey(
        Individual,
        on_delete=models.CASCADE,
        related_name="names",
    )
    name = models.CharField(max_length=255)
    name_type = models.CharField(max_length=50)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "individual_names"


class IndividualLicense(models.Model):
    id = models.BigAutoField(primary_key=True)
    individual = models.ForeignKey(
        Individual,
        on_delete=models.CASCADE,
        related_name="licenses",
    )
    regulator_name = models.CharField(max_length=255)
    license_type = models.CharField(max_length=100, null=True, blank=True)
    license_status = models.CharField(max_length=100, null=True, blank=True)
    license_number = models.CharField(max_length=100, null=True, blank=True)
    issue_date = models.DateField(null=True, blank=True)
    original_issue_date = models.DateField(null=True, blank=True)
    expiration_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "individual_licenses"


class IndividualRegulatoryAction(models.Model):
    id = models.BigAutoField(primary_key=True)
    individual = models.ForeignKey(
        Individual,
        on_delete=models.CASCADE,
        related_name="regulatory_actions",
    )
    action_source = models.CharField(max_length=50)
    authority_type = models.CharField(max_length=255, null=True, blank=True)
    action_type = models.CharField(max_length=255, null=True, blank=True)
    issue_date = models.DateField(null=True, blank=True)
    summary = models.TextField(null=True, blank=True)
    source_url = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "individual_regulatory_actions"


class Company(models.Model):
    id = models.BigAutoField(primary_key=True)
    nmls_id = models.CharField(max_length=50, unique=True)
    legal_name = models.CharField(max_length=255)
    trade_name = models.TextField(null=True, blank=True)
    phone = models.CharField(max_length=50, null=True, blank=True)
    fax = models.CharField(max_length=50, null=True, blank=True)
    website = models.CharField(max_length=255, null=True, blank=True)
    created_at = models.DateTimeField()
    street_address = models.TextField(null=True, blank=True)
    mailing_address = models.TextField(null=True, blank=True)
    toll_free_number = models.CharField(max_length=50, null=True, blank=True)
    email = models.CharField(max_length=255, null=True, blank=True)
    sponsored_mlos = models.IntegerField(null=True, blank=True)
    fiscal_year_end = models.CharField(max_length=20, null=True, blank=True)
    formed_in = models.CharField(max_length=255, null=True, blank=True)
    date_formed = models.DateField(null=True, blank=True)
    stock_symbol = models.CharField(max_length=50, null=True, blank=True)
    business_structure = models.CharField(max_length=255, null=True, blank=True)
    has_regulatory_actions = models.BooleanField(null=True, blank=True)
    active_branch_count = models.IntegerField(null=True, blank=True)
    inactive_branch_count = models.IntegerField(null=True, blank=True)
    branches_url = models.TextField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "companies"


class CompanyName(models.Model):
    id = models.BigAutoField(primary_key=True)
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="names",
    )
    name = models.CharField(max_length=255)
    name_type = models.CharField(max_length=50)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "company_names"


class CompanyLicense(models.Model):
    id = models.BigAutoField(primary_key=True)
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="licenses",
    )
    nmls_license_record_id = models.BigIntegerField(unique=True)
    regulator = models.ForeignKey(
        Regulator,
        on_delete=models.DO_NOTHING,
        related_name="company_licenses",
    )
    resident_agent = models.ForeignKey(
        ResidentAgent,
        on_delete=models.DO_NOTHING,
        null=True,
        blank=True,
        related_name="company_licenses",
    )
    license_name = models.CharField(max_length=255)
    license_number = models.CharField(max_length=100, null=True, blank=True)
    authorized_to_conduct_business = models.BooleanField()
    is_active = models.BooleanField()
    original_issue_date = models.DateField(null=True, blank=True)
    license_status = models.CharField(max_length=100, null=True, blank=True)
    status_date = models.DateField(null=True, blank=True)
    renewed_through = models.SmallIntegerField(null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "company_licenses"


class CompanyLicenseTradeName(models.Model):
    id = models.BigAutoField(primary_key=True)
    company_license = models.ForeignKey(
        CompanyLicense,
        on_delete=models.CASCADE,
        related_name="trade_names",
    )
    trade_name = models.CharField(max_length=255)

    class Meta:
        managed = False
        db_table = "company_license_trade_names"


class CompanyLicenseStatusHistory(models.Model):
    id = models.BigAutoField(primary_key=True)
    company_license = models.ForeignKey(
        CompanyLicense,
        on_delete=models.CASCADE,
        related_name="status_history",
    )
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    end_status_label = models.CharField(max_length=100, null=True, blank=True)
    authorized_to_conduct_business = models.BooleanField()

    class Meta:
        managed = False
        db_table = "company_license_status_history"


class CompanyRegulatoryAction(models.Model):
    id = models.BigAutoField(primary_key=True)
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="regulatory_actions",
    )
    regulator_name = models.CharField(max_length=255)
    regulator_url = models.TextField(null=True, blank=True)
    action_type = models.CharField(max_length=255)
    action_date = models.DateField(null=True, blank=True)
    multi_state_action_id = models.CharField(max_length=100, null=True, blank=True)
    docket_number = models.CharField(max_length=100, null=True, blank=True)
    document_title = models.CharField(max_length=255, null=True, blank=True)
    document_url = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "company_regulatory_actions"


class EmploymentRelationship(models.Model):
    id = models.BigAutoField(primary_key=True)
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="employment_relationships",
    )
    individual = models.ForeignKey(
        Individual,
        on_delete=models.CASCADE,
        related_name="employment_relationships",
    )
    authorization_status = models.CharField(max_length=100, null=True, blank=True)
    is_active = models.BooleanField()
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "employment_relationships"
