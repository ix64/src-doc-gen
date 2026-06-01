class SrcDocGenError(Exception):
    """Base exception for user-facing generation failures."""


class RepositoryError(SrcDocGenError):
    """Raised when the target repository cannot be inspected."""


class InsufficientSourceError(SrcDocGenError):
    """Raised when there are not enough filtered lines to fill the output."""

    def __init__(self, available: int, required: int) -> None:
        self.available = available
        self.required = required
        super().__init__(
            f"filtered source has {available} lines, but {required} lines are required"
        )
