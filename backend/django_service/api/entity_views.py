from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from accounts.models import Role
from api.nmls_queries import (
    get_company_profile,
    get_individual_profile,
    list_companies,
    list_individuals,
)
from api.serializers import (
    APIErrorSerializer,
    CompanyProfileResponseSerializer,
    EntityDirectorySerializer,
    IndividualProfileResponseSerializer,
)

MAX_DATABASE_ID = 9_223_372_036_854_775_807


def _positive_id(value):
    if not value.isascii() or not value.isdecimal():
        return None

    entity_id = int(value)
    if entity_id < 1 or entity_id > MAX_DATABASE_ID:
        return None
    return entity_id


class EntityDirectoryView(APIView):
    allowed_roles = tuple(Role.values)

    @extend_schema(
        responses={
            200: EntityDirectorySerializer,
            401: APIErrorSerializer,
            403: APIErrorSerializer,
        }
    )
    def get(self, request):
        role = request.user.role
        show_individuals = role in {Role.ADMIN, Role.GENERAL, Role.INDIVIDUAL}
        show_companies = role in {Role.ADMIN, Role.GENERAL, Role.COMPANY}
        data = {
            "individuals": list_individuals() if show_individuals else [],
            "companies": list_companies() if show_companies else [],
        }
        return Response(EntityDirectorySerializer(data).data)


class IndividualProfileView(APIView):
    allowed_roles = (Role.ADMIN, Role.GENERAL, Role.INDIVIDUAL)

    @extend_schema(
        responses={
            200: IndividualProfileResponseSerializer,
            401: APIErrorSerializer,
            403: APIErrorSerializer,
            404: APIErrorSerializer,
        }
    )
    def get(self, request, entity_id):
        parsed_id = _positive_id(entity_id)
        if parsed_id is None:
            raise NotFound("Not found")

        profile = get_individual_profile(
            parsed_id,
            is_admin=request.user.role == Role.ADMIN,
        )
        if profile is None:
            raise NotFound("Not found")
        serializer = IndividualProfileResponseSerializer(
            profile,
            context={"is_admin": request.user.role == Role.ADMIN},
        )
        return Response(serializer.data)


class CompanyProfileView(APIView):
    allowed_roles = (Role.ADMIN, Role.GENERAL, Role.COMPANY)

    @extend_schema(
        responses={
            200: CompanyProfileResponseSerializer,
            401: APIErrorSerializer,
            403: APIErrorSerializer,
            404: APIErrorSerializer,
        }
    )
    def get(self, request, entity_id):
        parsed_id = _positive_id(entity_id)
        if parsed_id is None:
            raise NotFound("Not found")

        profile = get_company_profile(
            parsed_id,
            is_admin=request.user.role == Role.ADMIN,
        )
        if profile is None:
            raise NotFound("Not found")
        serializer = CompanyProfileResponseSerializer(
            profile,
            context={"is_admin": request.user.role == Role.ADMIN},
        )
        return Response(serializer.data)
