"""Typed failures shared by the HTTP layer and the service core.

Each error carries a stable machine readable code plus the HTTP status
the transport should answer with, so handlers stay thin and tests can
assert on codes instead of message text.
"""


class RecoError(Exception):
    """Base class for every deliberate service failure."""

    code = "reco_error"
    http_status = 500

    def __init__(self, message, detail=None):
        super().__init__(message)
        self.message = message
        self.detail = detail

    def payload(self):
        body = {"error": self.code, "message": self.message}
        if self.detail is not None:
            body["detail"] = self.detail
        return body


class ValidationError(RecoError):
    code = "validation_error"
    http_status = 400


class NotFoundError(RecoError):
    code = "not_found"
    http_status = 404


class RateLimitError(RecoError):
    code = "rate_limited"
    http_status = 429


class InfraUnavailableError(RecoError):
    code = "infra_unavailable"
    http_status = 503


class ConflictError(RecoError):
    code = "conflict"
    http_status = 409


def error_payload(exc):
    """Render any exception into the wire error envelope."""
    if isinstance(exc, RecoError):
        return exc.http_status, exc.payload()
    if isinstance(exc, ValueError):
        wrapped = ValidationError(str(exc) or "invalid value")
        return wrapped.http_status, wrapped.payload()
    if isinstance(exc, KeyError):
        missing = NotFoundError("missing key: %s" % (exc.args[0],))
        return missing.http_status, missing.payload()
    fallback = RecoError("internal error")
    return fallback.http_status, fallback.payload()


def require(condition, message, detail=None):
    """Raise a validation failure unless the condition holds."""
    if not condition:
        raise ValidationError(message, detail=detail)
    return True


def describe_error_types():
    """Catalog of error codes for the service contract document."""
    classes = [RecoError, ValidationError, NotFoundError,
               RateLimitError, InfraUnavailableError, ConflictError]
    return {cls.code: cls.http_status for cls in classes}
