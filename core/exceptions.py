"""
Custom exception handler — wraps all DRF errors in a consistent JSON envelope.
"""

import logging

from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger("itemwise.errors")


def custom_exception_handler(exc, context):
    """
    Returns JSON in the shape:
        {
            "success": false,
            "error": {
                "code": 400,
                "message": "human-readable summary",
                "details": { ...original DRF error dict... }
            }
        }
    """
    response = exception_handler(exc, context)

    if response is not None:
        view = context.get("view")
        request = context.get("request")
        user_email = getattr(getattr(request, "user", None), "email", "anonymous")
        view_name = type(view).__name__ if view else "unknown"

        logger.warning(
            "[%s] %s raised in %s: %s",
            user_email,
            type(exc).__name__,
            view_name,
            exc,
        )

        response.data = {
            "success": False,
            "error": {
                "code": response.status_code,
                "message": _extract_message(response.data),
                "details": response.data,
            },
        }
    else:
        logger.exception("Unhandled server error: %s", exc)
        response = Response(
            {
                "success": False,
                "error": {
                    "code": 500,
                    "message": "An unexpected error occurred. Please try again.",
                    "details": {},
                },
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    return response


def _extract_message(data):
    """Pull a human-readable sentence out of DRF's error dict/list."""
    if isinstance(data, dict):
        if "detail" in data:
            return str(data["detail"])
        first_key = next(iter(data))
        first_val = data[first_key]
        if isinstance(first_val, list) and first_val:
            return f"{first_key}: {first_val[0]}"
        return str(first_val)
    if isinstance(data, list) and data:
        return str(data[0])
    return str(data)
