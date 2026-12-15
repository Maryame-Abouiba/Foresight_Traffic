"""Custom exceptions for Foresight Traffic."""


class ForesightError(Exception):
    """Base exception."""


class DatabaseError(ForesightError):
    """Database operation failed."""


class AuthenticationError(ForesightError):
    """Authentication failed."""


class RoutingError(ForesightError):
    """Route planning failed."""


class AccidentDetectionError(ForesightError):
    """Accident detection pipeline failed."""
