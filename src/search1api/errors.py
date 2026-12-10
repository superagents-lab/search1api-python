from __future__ import annotations

from typing import Any, Mapping, Optional


class Search1APIError(Exception):
    """Base exception for the Search1API SDK."""


class Search1APIConfigurationError(Search1APIError):
    pass


class UnknownEndpointError(Search1APIError, ValueError):
    """``client.social`` or ``client.ecommerce`` was asked for a platform or
    endpoint that does not exist. Raised before any request is sent; the
    message lists the valid names."""


class APIConnectionError(Search1APIError):
    pass


class APITimeoutError(APIConnectionError):
    pass


class APIStatusError(Search1APIError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        body: Optional[Mapping[str, Any]] = None,
        headers: Optional[Mapping[str, str]] = None,
        type: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.body = body
        self.headers = headers or {}
        # ``error.type`` of a Social Media API or E-commerce API error, such
        # as ``invalid_params`` or ``not_found``; None for other errors.
        self.type = type
        self.request_id = self.headers.get("x-request-id")


class BadRequestError(APIStatusError):
    pass


class AuthenticationError(APIStatusError):
    pass


class PaymentRequiredError(APIStatusError):
    pass


class NotFoundError(APIStatusError):
    pass


class UnprocessableEntityError(APIStatusError):
    pass


class RateLimitError(APIStatusError):
    pass


class InternalServerError(APIStatusError):
    pass


class DeepcrawlFailedError(Search1APIError):
    def __init__(self, response: Mapping[str, Any]) -> None:
        task_id = response.get("taskId", "unknown")
        message = (
            response.get("error")
            or response.get("message")
            or f"Deepcrawl task {task_id} failed"
        )
        super().__init__(str(message))
        self.response = response


class DeepcrawlTimeoutError(Search1APIError):
    def __init__(self, task_id: str, timeout: float) -> None:
        super().__init__(f"Deepcrawl task {task_id} did not finish within {timeout:g}s")
        self.task_id = task_id


def api_status_error(
    status_code: int,
    body: Optional[Mapping[str, Any]],
    headers: Mapping[str, str],
) -> APIStatusError:
    body = body or {}
    error = body.get("error")
    error_type: Optional[str] = None
    nested_message: Any = None
    if isinstance(error, Mapping):
        # /social and /ecommerce: {"success": false, "error": {"type", "message"}}
        nested_message = error.get("message")
        if isinstance(error.get("type"), str):
            error_type = error["type"]
        error = None
    message = (
        nested_message
        or body.get("message")
        or body.get("detail")
        or error
        or body.get("title")
        or f"Search1API request failed with status {status_code}"
    )
    error_class = {
        400: BadRequestError,
        401: AuthenticationError,
        402: PaymentRequiredError,
        404: NotFoundError,
        422: UnprocessableEntityError,
        429: RateLimitError,
    }.get(status_code, InternalServerError if status_code >= 500 else APIStatusError)
    return error_class(
        str(message),
        status_code=status_code,
        body=body,
        headers=headers,
        type=error_type,
    )
