"""MergeGuard: static regression analysis for Laravel pull requests."""

__version__ = "0.1.0"


class MergeGuardError(Exception):
    """An expected, user-facing failure (bad path, bad ref, not Laravel, ...)."""
