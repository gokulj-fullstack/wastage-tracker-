"""Safe DRF exception handling and server-side traceback logging.

Logs only request method, route path, view name, exception class, and Python
traceback. Never logs request bodies, headers, query parameters, cookies,
passwords, tokens, secret keys, or PII. Never exposes tracebacks to clients.
"""
import logging

from redis.exceptions import RedisError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("common.errors")


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        return response

    request = context.get("request")
    view = context.get("view")
    method = getattr(request, "method", "UNKNOWN")
    path = getattr(request, "path", "UNKNOWN")
    view_name = type(view).__name__ if view is not None else "UnknownView"

    logger.error(
        "Unhandled API exception method=%s path=%s view=%s error_type=%s",
        method,
        path,
        view_name,
        type(exc).__name__,
        exc_info=(type(exc), exc, exc.__traceback__),
    )

    # Fail closed on cache/Redis outages without bypassing throttling or lockout.
    if isinstance(exc, RedisError):
        return Response(
            {"detail": "Service temporarily unavailable. Please try again shortly."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return Response(
        {"detail": "Internal server error."},
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
