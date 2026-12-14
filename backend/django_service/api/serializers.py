from rest_framework import serializers


class RegistrationSerializer(serializers.Serializer):
    username = serializers.CharField(
        max_length=150,
        allow_blank=True,
        trim_whitespace=False,
    )
    password = serializers.CharField(
        allow_blank=True,
        max_length=128,
        trim_whitespace=False,
        write_only=True,
    )


class CredentialsSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, trim_whitespace=False)
    password = serializers.CharField(
        max_length=128,
        trim_whitespace=False,
        write_only=True,
    )


class APIErrorSerializer(serializers.Serializer):
    detail = serializers.CharField()


class TokenErrorSerializer(APIErrorSerializer):
    code = serializers.CharField()


class RegistrationResponseSerializer(serializers.Serializer):
    message = serializers.CharField()


class LoginResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    role = serializers.CharField()
    csrf_token = serializers.CharField()


class CurrentUserResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    role = serializers.CharField()


class RefreshResponseSerializer(serializers.Serializer):
    message = serializers.CharField()


class ProjectedRecordSerializer(serializers.Serializer):
    field_types = {}

    def get_fields(self):
        return {
            name: field_type(required=False, allow_null=True)
            for name, field_type in self.field_types.items()
        }

    def to_representation(self, instance):
        data = super().to_representation(instance)
        return {name: value for name, value in data.items() if value is not None}


class IndividualDirectoryItemSerializer(ProjectedRecordSerializer):
    field_types = {
        "id": serializers.IntegerField,
        "nmls_id": serializers.CharField,
        "display_name": serializers.CharField,
    }


class CompanyDirectoryItemSerializer(ProjectedRecordSerializer):
    field_types = {
        "id": serializers.IntegerField,
        "nmls_id": serializers.CharField,
        "legal_name": serializers.CharField,
    }


class EntityDirectorySerializer(serializers.Serializer):
    individuals = IndividualDirectoryItemSerializer(many=True)
    companies = CompanyDirectoryItemSerializer(many=True)


class IndividualBasicProfileSerializer(ProjectedRecordSerializer):
    field_types = {
        "nmls_id": serializers.CharField,
        "first_name": serializers.CharField,
        "middle_name": serializers.CharField,
        "last_name": serializers.CharField,
        "display_name": serializers.CharField,
        "other_names": serializers.CharField,
        "prior_other_names": serializers.CharField,
        "prior_legal_names": serializers.CharField,
        "phone": serializers.CharField,
        "fax": serializers.CharField,
    }


class IndividualAdminProfileSerializer(IndividualBasicProfileSerializer):
    field_types = {
        **IndividualBasicProfileSerializer.field_types,
        "id": serializers.IntegerField,
        "created_at": serializers.DateTimeField,
    }


class CompanyBasicProfileSerializer(ProjectedRecordSerializer):
    field_types = {
        "nmls_id": serializers.CharField,
        "legal_name": serializers.CharField,
        "display_name": serializers.CharField,
        "street_address": serializers.CharField,
        "mailing_address": serializers.CharField,
        "phone": serializers.CharField,
        "toll_free_number": serializers.CharField,
        "fax": serializers.CharField,
        "website": serializers.CharField,
        "email": serializers.CharField,
    }


class CompanyAdminProfileSerializer(CompanyBasicProfileSerializer):
    field_types = {
        **CompanyBasicProfileSerializer.field_types,
        "id": serializers.IntegerField,
        "trade_name": serializers.CharField,
        "created_at": serializers.DateTimeField,
        "sponsored_mlos": serializers.IntegerField,
        "fiscal_year_end": serializers.CharField,
        "formed_in": serializers.CharField,
        "date_formed": serializers.DateField,
        "stock_symbol": serializers.CharField,
        "business_structure": serializers.CharField,
        "has_regulatory_actions": serializers.BooleanField,
        "active_branch_count": serializers.IntegerField,
        "inactive_branch_count": serializers.IntegerField,
        "branches_url": serializers.CharField,
    }


class IndividualRegulatoryActionSerializer(ProjectedRecordSerializer):
    field_types = {
        "id": serializers.IntegerField,
        "action_source": serializers.CharField,
        "authority_type": serializers.CharField,
        "action_type": serializers.CharField,
        "issue_date": serializers.DateField,
        "summary": serializers.CharField,
        "source_url": serializers.CharField,
        "created_at": serializers.DateTimeField,
    }


class IndividualNameSerializer(ProjectedRecordSerializer):
    field_types = {
        "id": serializers.IntegerField,
        "name": serializers.CharField,
        "name_type": serializers.CharField,
        "created_at": serializers.DateTimeField,
    }


class IndividualLicenseSerializer(ProjectedRecordSerializer):
    field_types = {
        "id": serializers.IntegerField,
        "regulator_name": serializers.CharField,
        "license_type": serializers.CharField,
        "license_status": serializers.CharField,
        "license_number": serializers.CharField,
        "original_issue_date": serializers.DateField,
        "expiration_date": serializers.DateField,
        "created_at": serializers.DateTimeField,
    }


class EmploymentRelationshipSerializer(ProjectedRecordSerializer):
    field_types = {
        "id": serializers.IntegerField,
        "company_id": serializers.IntegerField,
        "individual_id": serializers.IntegerField,
        "authorization_status": serializers.CharField,
        "is_active": serializers.BooleanField,
        "start_date": serializers.DateField,
        "end_date": serializers.DateField,
        "created_at": serializers.DateTimeField,
        "company_nmls_id": serializers.CharField,
        "company_legal_name": serializers.CharField,
        "individual_nmls_id": serializers.CharField,
        "individual_name": serializers.CharField,
    }


class IndividualRelatedRecordsSerializer(serializers.Serializer):
    names = IndividualNameSerializer(many=True, required=False)
    licenses = IndividualLicenseSerializer(many=True, required=False)
    employment_relationships = EmploymentRelationshipSerializer(
        many=True,
        required=False,
    )


class IndividualProfileResponseSerializer(serializers.Serializer):
    individual = IndividualAdminProfileSerializer()
    regulatory_actions = IndividualRegulatoryActionSerializer(many=True)
    related = IndividualRelatedRecordsSerializer()

    def get_fields(self):
        fields = super().get_fields()
        if self.context.get("is_admin") is False:
            fields["individual"] = IndividualBasicProfileSerializer()
            fields["related"] = serializers.DictField(
                child=serializers.JSONField(),
                required=False,
            )
        return fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if self.context.get("is_admin") is False:
            data["related"] = {}
        return data


class CompanyNameSerializer(ProjectedRecordSerializer):
    field_types = {
        "id": serializers.IntegerField,
        "name": serializers.CharField,
        "name_type": serializers.CharField,
        "created_at": serializers.DateTimeField,
    }


class CompanyLicenseSerializer(ProjectedRecordSerializer):
    field_types = {
        "id": serializers.IntegerField,
        "company_id": serializers.IntegerField,
        "nmls_license_record_id": serializers.IntegerField,
        "regulator_id": serializers.IntegerField,
        "resident_agent_id": serializers.IntegerField,
        "license_name": serializers.CharField,
        "license_number": serializers.CharField,
        "authorized_to_conduct_business": serializers.BooleanField,
        "is_active": serializers.BooleanField,
        "original_issue_date": serializers.DateField,
        "license_status": serializers.CharField,
        "status_date": serializers.DateField,
        "renewed_through": serializers.IntegerField,
        "regulator_name": serializers.CharField,
        "regulator_home_url": serializers.CharField,
        "regulator_complaint_url": serializers.CharField,
        "agent_company_name": serializers.CharField,
        "agent_name": serializers.CharField,
        "agent_title": serializers.CharField,
        "agent_address": serializers.CharField,
        "agent_phone": serializers.CharField,
        "agent_fax": serializers.CharField,
        "created_at": serializers.DateTimeField,
    }


class CompanyLicenseTradeNameSerializer(ProjectedRecordSerializer):
    field_types = {
        "id": serializers.IntegerField,
        "company_license_id": serializers.IntegerField,
        "trade_name": serializers.CharField,
        "license_name": serializers.CharField,
        "license_number": serializers.CharField,
        "nmls_license_record_id": serializers.IntegerField,
    }


class CompanyLicenseStatusSerializer(ProjectedRecordSerializer):
    field_types = {
        "id": serializers.IntegerField,
        "company_license_id": serializers.IntegerField,
        "start_date": serializers.DateField,
        "end_date": serializers.DateField,
        "end_status_label": serializers.CharField,
        "authorized_to_conduct_business": serializers.BooleanField,
        "license_name": serializers.CharField,
        "license_number": serializers.CharField,
        "nmls_license_record_id": serializers.IntegerField,
    }


class CompanyRegulatoryActionSerializer(ProjectedRecordSerializer):
    field_types = {
        "id": serializers.IntegerField,
        "company_id": serializers.IntegerField,
        "regulator_name": serializers.CharField,
        "regulator_url": serializers.CharField,
        "action_type": serializers.CharField,
        "action_date": serializers.DateField,
        "multi_state_action_id": serializers.CharField,
        "docket_number": serializers.CharField,
        "document_title": serializers.CharField,
        "document_url": serializers.CharField,
        "created_at": serializers.DateTimeField,
    }


class CompanyRelatedRecordsSerializer(serializers.Serializer):
    names = CompanyNameSerializer(many=True, required=False)
    licenses = CompanyLicenseSerializer(many=True, required=False)
    license_trade_names = CompanyLicenseTradeNameSerializer(
        many=True,
        required=False,
    )
    license_status_history = CompanyLicenseStatusSerializer(
        many=True,
        required=False,
    )
    regulatory_actions = CompanyRegulatoryActionSerializer(
        many=True,
        required=False,
    )
    employment_relationships = EmploymentRelationshipSerializer(
        many=True,
        required=False,
    )


class CompanyProfileResponseSerializer(serializers.Serializer):
    company = CompanyAdminProfileSerializer()
    related = CompanyRelatedRecordsSerializer()

    def get_fields(self):
        fields = super().get_fields()
        if self.context.get("is_admin") is False:
            fields["company"] = CompanyBasicProfileSerializer()
            fields["related"] = serializers.DictField(
                child=serializers.JSONField(),
                required=False,
            )
        return fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if self.context.get("is_admin") is False:
            data["related"] = {}
        return data

