"""Controlled, machine-readable domain errors shared by REST and MCP."""


class DomainError(Exception):
    code = "bad_request"
    status = 400

    def __init__(self, message: str, *, code: str | None = None, details: object = None):
        super().__init__(message)
        self.message = message
        self.code = code or self.code
        self.details = details

    def as_dict(self) -> dict:
        data = {"code": self.code, "message": self.message}
        if self.details is not None:
            data["details"] = self.details
        return data


class ValidationFailed(DomainError):
    code, status = "validation_error", 422


class NotFound(DomainError):
    code, status = "not_found", 404


class Conflict(DomainError):
    code, status = "conflict", 409


class InsufficientStock(Conflict):
    code = "insufficient_stock"


class Unauthorized(DomainError):
    code, status = "unauthorized", 401


class Forbidden(DomainError):
    code, status = "forbidden", 403


class ServiceUnavailable(DomainError):
    code, status = "service_unavailable", 503
