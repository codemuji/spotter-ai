"""Shared errors for the planning pipeline."""


class PlanError(Exception):
    """User-facing pipeline failure with an HTTP status and kind tag."""

    def __init__(self, kind, message, status=502):
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.status = status
