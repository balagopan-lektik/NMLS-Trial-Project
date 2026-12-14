from django.conf import settings
from django.http import JsonResponse
from django.middleware.csrf import CsrfViewMiddleware

STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _csrf_probe(request):
    return None


class ApiRequestProtectionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.csrf_middleware = CsrfViewMiddleware(lambda request: None)

    def __call__(self, request):
        if (
            request.path.startswith("/api/")
            and request.method in STATE_CHANGING_METHODS
        ):
            origin = request.headers.get("Origin")
            if origin not in settings.FRONTEND_ORIGINS:
                return JsonResponse(
                    {"detail": "Request origin is not allowed"},
                    status=403,
                )

            self.csrf_middleware.process_request(request)
            rejection = self.csrf_middleware.process_view(
                request,
                _csrf_probe,
                (),
                {},
            )
            if rejection is not None:
                return JsonResponse(
                    {"detail": "CSRF validation failed"},
                    status=403,
                )

        return self.get_response(request)
