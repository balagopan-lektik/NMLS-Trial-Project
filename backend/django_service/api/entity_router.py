from typing import Union

from ninja import Router
from ninja.errors import HttpError

from accounts.models import Role
from api.authentication import CookieJWTAuth
from api.nmls_queries import (
    get_company_profile,
    get_individual_profile,
    list_companies,
    list_individuals,
)
from api.permissions import require_roles
from api.schemas import (
    APIErrorOut,
    CompanyProfileAdminOut,
    CompanyProfileBasicOut,
    EntityDirectoryOut,
    IndividualProfileAdminOut,
    IndividualProfileBasicOut,
)

MAX_DATABASE_ID = 9_223_372_036_854_775_807

entity_router = Router(tags=["entities"], auth=CookieJWTAuth())


def _positive_id(value: str):
    if not value.isascii() or not value.isdecimal():
        return None

    entity_id = int(value)
    if entity_id < 1 or entity_id > MAX_DATABASE_ID:
        return None
    return entity_id


@entity_router.get(
    "/entities",
    response={
        200: EntityDirectoryOut,
        401: APIErrorOut,
        403: APIErrorOut,
    },
)
@require_roles(tuple(Role.values))
def entity_directory(request):
    role = request.auth.role
    show_individuals = role in {Role.ADMIN, Role.GENERAL, Role.INDIVIDUAL}
    show_companies = role in {Role.ADMIN, Role.GENERAL, Role.COMPANY}
    return {
        "individuals": list_individuals() if show_individuals else [],
        "companies": list_companies() if show_companies else [],
    }


@entity_router.get(
    "/individuals/{entity_id}",
    response={
        200: Union[IndividualProfileAdminOut, IndividualProfileBasicOut],
        401: APIErrorOut,
        403: APIErrorOut,
        404: APIErrorOut,
    },
)
@require_roles((Role.ADMIN, Role.GENERAL, Role.INDIVIDUAL))
def individual_profile(request, entity_id: str):
    parsed_id = _positive_id(entity_id)
    if parsed_id is None:
        raise HttpError(404, "Not found")

    is_admin = request.auth.role == Role.ADMIN
    profile = get_individual_profile(parsed_id, is_admin=is_admin)
    if profile is None:
        raise HttpError(404, "Not found")

    if is_admin:
        return IndividualProfileAdminOut.model_validate(profile)
    return IndividualProfileBasicOut.model_validate(
        {
            "individual": profile["individual"],
            "regulatory_actions": profile["regulatory_actions"],
            "related": {},
        }
    )


@entity_router.get(
    "/companies/{entity_id}",
    response={
        200: Union[CompanyProfileAdminOut, CompanyProfileBasicOut],
        401: APIErrorOut,
        403: APIErrorOut,
        404: APIErrorOut,
    },
)
@require_roles((Role.ADMIN, Role.GENERAL, Role.COMPANY))
def company_profile(request, entity_id: str):
    parsed_id = _positive_id(entity_id)
    if parsed_id is None:
        raise HttpError(404, "Not found")

    is_admin = request.auth.role == Role.ADMIN
    profile = get_company_profile(parsed_id, is_admin=is_admin)
    if profile is None:
        raise HttpError(404, "Not found")

    if is_admin:
        return CompanyProfileAdminOut.model_validate(profile)
    return CompanyProfileBasicOut.model_validate(
        {
            "company": profile["company"],
            "related": {},
        }
    )
