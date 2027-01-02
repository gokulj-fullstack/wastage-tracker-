"""CORS middleware: permissive in DEBUG, strict explicit allowlist in production."""
from django.conf import settings
from django.http import HttpResponse


def _allowed_origin(origin):
    if not origin:
        return False
    if settings.DEBUG:
        return True
    return origin in getattr(settings, "CORS_ALLOWED_ORIGINS", [])


class LocalDevCorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin")
        allowed = _allowed_origin(origin)
        if request.method == "OPTIONS":
            response = HttpResponse(status=204 if allowed else 403)
        else:
            response = self.get_response(request)
        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Vary"] = "Origin"
            response["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            response["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
        return response
