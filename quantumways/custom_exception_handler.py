import logging

from rest_framework import status
from rest_framework.exceptions import ParseError, Throttled
from rest_framework.views import exception_handler

from quantumways.utils import extract_first_error_message, response_message_utils

logger = logging.getLogger(__name__)

DEFAULT_ERROR_MESSAGE = "Something went wrong while processing your request"


def custom_exception_handler(exc, context):
    if isinstance(exc, ParseError):
        return response_message_utils(
            message="Invalid JSON format in request body",
            status_code=status.HTTP_400_BAD_REQUEST
        )

    response = exception_handler(exc, context)

    if isinstance(exc, Throttled) and response is not None:
        # Keep DRF's Retry-After header.
        response.data = {"message": "You are sending too many requests. Please try again later."}
        return response

    view = context.get("view")

    if response is None:
        logger.exception(
            "Unhandled exception in %s",
            view.__class__.__name__ if view is not None else "unknown view",
        )
        return response_message_utils(
            message=getattr(view, "error_message", DEFAULT_ERROR_MESSAGE),
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    if response.status_code == status.HTTP_404_NOT_FOUND and view is not None:
        message = getattr(view, "not_found_message", None) or extract_first_error_message(response.data)
        if message:
            return response_message_utils(
                message=message,
                status_code=status.HTTP_404_NOT_FOUND
            )

    if response.status_code == status.HTTP_400_BAD_REQUEST:
        message = extract_first_error_message(response.data)
        if message:
            response.data = {"message": message}

    return response
