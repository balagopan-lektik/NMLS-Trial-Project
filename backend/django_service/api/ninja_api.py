from django.http import JsonResponse
from ninja import NinjaAPI
from ninja.errors import AuthenticationError, HttpError, ValidationError

from api.auth_router import auth_router, protected_auth_router
from api.entity_router import entity_router

api = NinjaAPI(
    title="Lektik API",
    version="1.0.0",
    openapi_url="/schema",
    docs_url=None,
)

api.add_router("/auth", auth_router)
api.add_router("/auth", protected_auth_router)
api.add_router("", entity_router)


@api.exception_handler(AuthenticationError)
def handle_authentication_error(request, exc):
    return JsonResponse({"detail": "Authentication required"}, status=401)


@api.exception_handler(HttpError)
def handle_http_error(request, exc):
    return JsonResponse({"detail": exc.message}, status=exc.status_code)


@api.exception_handler(ValidationError)
def handle_validation_error(request, exc):
    errors = exc.errors
    if isinstance(errors, list) and errors:
        messages = []
        for error in errors:
            loc = ".".join(str(part) for part in error.get("loc", ()) if part != "body")
            msg = error.get("msg", "Invalid input")
            messages.append(f"{loc}: {msg}" if loc else msg)
        detail = "; ".join(messages)
    else:
        detail = "Invalid request"
    return JsonResponse({"detail": detail}, status=400)
